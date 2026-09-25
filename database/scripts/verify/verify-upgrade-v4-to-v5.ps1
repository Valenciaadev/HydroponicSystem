param(
    [string]$Image = "mariadb:10.6.23",
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$DatabaseRoot = Join-Path $RepoRoot "database"
$Migration005 = Join-Path $DatabaseRoot "core\migrations\005_sync_ingest.sql"

foreach ($RequiredPath in @($Migration005)) {
    if (-not (Test-Path $RequiredPath)) {
        throw "No existe el recurso requerido: $RequiredPath"
    }
}

$TestContainer = (
    "hydrobox-db-v4-v5-test-" +
    (Get-Date -Format "yyyyMMddHHmmss") + "-" +
    ([guid]::NewGuid().ToString("N").Substring(0, 6))
)

$ContainerCreated = $false
$Succeeded = $false

function Invoke-ContainerSqlFile {
    param([Parameter(Mandatory = $true)][string]$Path)

    $relativePath = [System.IO.Path]::GetRelativePath($RepoRoot, $Path)
    Write-Host ">>> Ejecutando: $relativePath"
    Get-Content $Path -Raw |
        docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) {
        throw "Falló el archivo SQL: $relativePath"
    }
}

function Invoke-SortedSqlDirectory {
    param([Parameter(Mandatory = $true)][string]$Path)

    if (-not (Test-Path $Path)) { return }
    foreach ($File in @(Get-ChildItem $Path -File -Filter "*.sql" | Sort-Object Name)) {
        Invoke-ContainerSqlFile -Path $File.FullName
    }
}

try {
    Write-Host ""
    Write-Host "============================================"
    Write-Host " HydroBox Core - Upgrade v4 -> v5"
    Write-Host "============================================"
    Write-Host "Contenedor: $TestContainer"

    docker run -d `
        --name $TestContainer `
        -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 `
        $Image | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible crear el contenedor temporal."
    }
    $ContainerCreated = $true

    $ready = $false
    for ($i = 1; $i -le 60; $i++) {
        $serverState = docker exec $TestContainer mariadb -uroot -N -B `
            -e "SELECT @@port, @@skip_networking;" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $parts = $serverState -split "`t"
            if ($parts.Count -eq 2 -and $parts[0] -eq "3306" `
                -and $parts[1] -eq "0") {
                $ready = $true
                break
            }
        }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) {
        throw "MariaDB temporal no estuvo lista después de 60 segundos."
    }

    Invoke-ContainerSqlFile -Path (
        Join-Path $DatabaseRoot "scripts\init\00_create_database.sql"
    )

    $V4TableFiles = @(
        Get-ChildItem (Join-Path $DatabaseRoot "core\ddl\tables") `
            -File -Filter "*.sql" |
            Where-Object {
                $_.BaseName -match '^(\d+)_' -and [int]$Matches[1] -le 22
            } |
            Sort-Object Name
    )
    if ($V4TableFiles.Count -ne 22) {
        throw "Baseline v4 inesperado: $($V4TableFiles.Count) tablas."
    }
    foreach ($File in $V4TableFiles) {
        Invoke-ContainerSqlFile -Path $File.FullName
    }

    # El DDL fresh actual ya incorpora la correlación por command_uuid de v5.
    # Se retira solo en este contenedor efímero para reconstruir Core v4.
    $V4CompatibilitySql = @"
USE ``hydrobox``;
ALTER TABLE ``dosing_requests``
    DROP FOREIGN KEY ``dosing_requests_fk_command_identity``,
    DROP INDEX ``dosing_requests_fk_command_identity``,
    DROP CONSTRAINT ``dosing_requests_ck_correlation_pair``,
    DROP CONSTRAINT ``dosing_requests_ck_status_lifecycle``,
    DROP INDEX ``dosing_requests_uq_command_uuid``,
    DROP COLUMN ``command_uuid``,
    ADD CONSTRAINT ``dosing_requests_ck_correlation_pair``
        CHECK ((``actuator_command_id`` IS NULL AND ``correlated_at`` IS NULL)
            OR (``actuator_command_id`` IS NOT NULL AND ``correlated_at`` IS NOT NULL)),
    ADD CONSTRAINT ``dosing_requests_ck_status_lifecycle``
        CHECK (
            (``status_key`` = 'pending' AND ``actuator_command_id`` IS NULL
             AND ``nutrient_application_id`` IS NULL AND ``completed_at`` IS NULL
             AND ``failed_at`` IS NULL AND ``error_message`` IS NULL)
            OR
            (``status_key`` = 'command_created' AND ``actuator_command_id`` IS NOT NULL
             AND ``nutrient_application_id`` IS NULL AND ``completed_at`` IS NULL
             AND ``failed_at`` IS NULL AND ``error_message`` IS NULL)
            OR
            (``status_key`` = 'completed' AND ``actuator_command_id`` IS NOT NULL
             AND ``nutrient_application_id`` IS NOT NULL AND ``completed_at`` IS NOT NULL
             AND ``failed_at`` IS NULL AND ``error_message`` IS NULL)
            OR
            (``status_key`` = 'failed' AND ``nutrient_application_id`` IS NULL
             AND ``completed_at`` IS NULL AND ``failed_at`` IS NOT NULL
             AND CHAR_LENGTH(TRIM(``error_message``)) > 0)
            OR
            (``status_key`` = 'expired' AND ``actuator_command_id`` IS NULL
             AND ``nutrient_application_id`` IS NULL AND ``completed_at`` IS NULL
             AND ``failed_at`` IS NULL AND ``error_message`` IS NULL)
        );
ALTER TABLE ``actuator_commands``
    DROP INDEX ``actuator_commands_uq_id_uuid_actuator``;
"@
    $V4CompatibilitySql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible reconstruir el DDL Core v4."
    }

    foreach ($RelativeDirectory in @(
        "core\ddl\functions",
        "core\ddl\procedures",
        "core\ddl\views",
        "core\dml\catalogs"
    )) {
        Invoke-SortedSqlDirectory -Path (Join-Path $DatabaseRoot $RelativeDirectory)
    }
    Invoke-ContainerSqlFile -Path (
        Join-Path $DatabaseRoot "core\dml\seeds\01_actuator_states.sql"
    )

    $V4VersionsAndFixture = @"
USE ``hydrobox``;
INSERT INTO ``schema_versions``
    (``version_number``, ``version_key``, ``description``)
VALUES
    (1, 'core-v2-initial', 'Versión inicial del esquema Core de HydroBox v2.'),
    (2, 'core-v2-single-active-cycle', 'Garantiza un único ciclo de cultivo activo en HydroBox.'),
    (3, 'core-v3-automation-scheduling', 'Agrega reglas, calendarios y ejecuciones de Automation.'),
    (4, 'core-v4-api-control-intents', 'Agrega versionado Automation e intenciones durables de dosificación.');
INSERT INTO ``sync_outbox``
    (``event_uuid``, ``event_type``, ``aggregate_type``, ``aggregate_key``,
     ``source_key``, ``payload_version``, ``payload``, ``occurred_at``)
VALUES
    ('50000000-0000-4000-8000-000000000061', 'upgrade.fixture', 'device',
     'edge_main', 'web', 1, '{"preserve":true}',
     '2026-09-09 10:00:00.000000');
"@
    $V4VersionsAndFixture |
        docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible construir el fixture Core v4."
    }

    $PreUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM hydrobox.sync_outbox WHERE event_uuid='50000000-0000-4000-8000-000000000061');"
    if ($LASTEXITCODE -ne 0 -or $PreUpgrade -ne "4`t1") {
        throw "El baseline previo no corresponde a Core v4."
    }

    Write-Host "=== Aplicando migration 005 ==="
    Invoke-ContainerSqlFile -Path $Migration005

    $PostUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME IN ('sync_ingest_batches','sync_ingest_events','sync_event_receipts')), (SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='hydrobox' AND TRIGGER_NAME='sync_event_receipts_bu_immutable'), (SELECT COUNT(*) FROM hydrobox.sync_outbox WHERE event_uuid='50000000-0000-4000-8000-000000000061');"
    if ($LASTEXITCODE -ne 0 -or $PostUpgrade -ne "5`t3`t1`t1") {
        throw "Migration 005 no creó Core v5 o no preservó el fixture."
    }

    $CleanupSql = @"
USE ``hydrobox``;
DELETE FROM ``sync_outbox``
WHERE ``event_uuid`` = '50000000-0000-4000-8000-000000000061';
"@
    $CleanupSql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible limpiar el fixture Core v4."
    }

    $CleanV5 = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_TYPE='BASE TABLE'), (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM hydrobox.sync_outbox);"
    if ($LASTEXITCODE -ne 0 -or $CleanV5 -ne "25`t5`t0") {
        throw "Core v5 no quedó limpio después del upgrade aislado."
    }
    $Succeeded = $true

    Write-Host ""
    Write-Host "============================================"
    Write-Host " Upgrade Core v4 -> v5 validado"
    Write-Host "============================================"
}
finally {
    if ($ContainerCreated) {
        if (-not $Succeeded -and $KeepContainerOnFailure) {
            Write-Host "Contenedor de diagnóstico conservado: $TestContainer"
        }
        else {
            docker rm -f $TestContainer 2>$null | Out-Null
            Write-Host "OK: contenedor temporal eliminado."
        }
    }
}
