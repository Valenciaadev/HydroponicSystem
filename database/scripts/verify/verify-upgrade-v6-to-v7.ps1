param(
    [string]$Image = "mariadb:10.6.23",
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$DatabaseRoot = Join-Path $RepoRoot "database"
$Migration007 = Join-Path $DatabaseRoot "core\migrations\007_smart_rules.sql"
$FreshVerifyScript = Join-Path $DatabaseRoot "scripts\verify\verify-fresh-install.ps1"

foreach ($RequiredPath in @($Migration007, $FreshVerifyScript)) {
    if (-not (Test-Path $RequiredPath)) {
        throw "No existe el recurso requerido: $RequiredPath"
    }
}

$TestContainer = (
    "hydrobox-db-v6-v7-test-" + (Get-Date -Format "yyyyMMddHHmmss") + "-" +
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
    if ($LASTEXITCODE -ne 0) { throw "Falló el archivo SQL: $relativePath" }
}

function Invoke-SortedSqlDirectory {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-Path $Path)) { return }
    foreach ($File in @(Get-ChildItem $Path -File -Filter "*.sql" | Sort-Object Name)) {
        # Historical v6 must not install triggers requiring newer tables.
        if ($File.Name -in @('05_local_command_registration_immutable.sql', '06_control_authority_immutable.sql')) { continue }
        Invoke-ContainerSqlFile -Path $File.FullName
    }
}

try {
    Write-Host "HydroBox Core - Upgrade v6 -> v7"
    Write-Host "Contenedor: $TestContainer"

    docker run -d --name $TestContainer -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 $Image |
        Out-Null
    if ($LASTEXITCODE -ne 0) { throw "No fue posible crear el contenedor temporal." }
    $ContainerCreated = $true

    $ready = $false
    for ($i = 1; $i -le 60; $i++) {
        $serverState = docker exec $TestContainer mariadb -uroot -N -B `
            -e "SELECT @@port, @@skip_networking;" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $parts = $serverState -split "`t"
            if ($parts.Count -eq 2 -and $parts[0] -eq "3306" -and $parts[1] -eq "0") {
                $ready = $true
                break
            }
        }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw "MariaDB temporal no estuvo lista después de 60 segundos." }

    Invoke-ContainerSqlFile -Path (Join-Path $DatabaseRoot "scripts\init\00_create_database.sql")

    $V6TableFiles = @(
        Get-ChildItem (Join-Path $DatabaseRoot "core\ddl\tables") -File -Filter "*.sql" |
            Where-Object { $_.BaseName -match '^(\d+)_' -and [int]$Matches[1] -le 29 } |
            Sort-Object Name
    )
    if ($V6TableFiles.Count -ne 29) {
        throw "Baseline v6 inesperado: $($V6TableFiles.Count) tablas."
    }
    foreach ($File in $V6TableFiles) { Invoke-ContainerSqlFile -Path $File.FullName }

    # El DDL fresh actual ya incorpora el indice compuesto requerido por v7.
    # Se retira solo en este contenedor efimero para reconstruir Core v6 real.
    $V6CompatibilitySql = @"
USE ``hydrobox``;
ALTER TABLE ``actuators`` DROP INDEX ``actuators_uq_id_type``;
ALTER TABLE ``actuator_commands``
    DROP CONSTRAINT ``actuator_commands_ck_origin``,
    DROP INDEX ``actuator_commands_uq_id_origin``,
    DROP COLUMN ``origin_key``;
"@
    $V6CompatibilitySql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible reconstruir el DDL Core v6."
    }

    foreach ($RelativeDirectory in @(
        "core\ddl\functions", "core\ddl\procedures", "core\ddl\triggers",
        "core\ddl\views", "core\dml\catalogs"
    )) {
        Invoke-SortedSqlDirectory -Path (Join-Path $DatabaseRoot $RelativeDirectory)
    }
    Invoke-ContainerSqlFile -Path (Join-Path $DatabaseRoot "core\dml\seeds\01_actuator_states.sql")

    $V6VersionsAndFixture = @"
USE ``hydrobox``;
INSERT INTO ``schema_versions`` (``version_number``, ``version_key``, ``description``)
VALUES
 (1, 'core-v2-initial', 'Versión inicial del esquema Core de HydroBox v2.'),
 (2, 'core-v2-single-active-cycle', 'Garantiza un único ciclo de cultivo activo en HydroBox.'),
 (3, 'core-v3-automation-scheduling', 'Agrega reglas, calendarios y ejecuciones de Automation.'),
 (4, 'core-v4-api-control-intents', 'Agrega versionado Automation e intenciones durables de dosificación.'),
 (5, 'core-v5-sync-ingest', 'Agrega batches, event log y receipts durables para Sync v1.'),
 (6, 'core-v6-alerts-notifications', 'Agrega incidentes, eventos, ACK humano e intentos de notificación.');
INSERT INTO ``alerts``
 (``alert_uuid``, ``alert_key``, ``severity_key``, ``subject_type``, ``subject_key``,
  ``dedupe_key``, ``active_dedupe_key``, ``status_key``, ``summary``, ``detail``,
  ``first_occurred_at``, ``last_occurred_at``, ``last_evaluated_at``)
VALUES
 ('70000000-0000-4000-8000-000000000071', 'upgrade_fixture', 'info', 'device',
  'edge_main', 'upgrade_fixture:device:edge_main', 'upgrade_fixture:device:edge_main',
  'open', 'Fixture upgrade', 'Debe sobrevivir migration 007.',
  '2026-09-26 10:00:00.000000', '2026-09-26 10:00:00.000000',
  '2026-09-26 10:00:00.000000');
"@
    $V6VersionsAndFixture | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible construir el fixture Core v6." }

    $PreUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM hydrobox.alerts WHERE alert_uuid='70000000-0000-4000-8000-000000000071');"
    if ($LASTEXITCODE -ne 0 -or $PreUpgrade -ne "6`t1") {
        throw "El baseline previo no corresponde a Core v6."
    }

    Invoke-ContainerSqlFile -Path $Migration007

    $PostUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME='smart_rules'), (SELECT COUNT(*) FROM information_schema.STATISTICS WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME='actuators' AND INDEX_NAME='actuators_uq_id_type'), (SELECT COUNT(*) FROM hydrobox.alerts WHERE alert_uuid='70000000-0000-4000-8000-000000000071');"
    if ($LASTEXITCODE -ne 0 -or $PostUpgrade -ne "7`t1`t2`t1") {
        throw "Migration 007 no creó Core v7 o no preservó el fixture."
    }

    $CleanupSql = @"
USE ``hydrobox``;
DELETE FROM ``alerts`` WHERE ``alert_uuid`` = '70000000-0000-4000-8000-000000000071';
"@
    $CleanupSql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible limpiar el fixture Core v6." }

    & $FreshVerifyScript -ContainerName $TestContainer -SchemaVersion 7
    $Succeeded = $true
    Write-Host "Upgrade Core v6 -> v7 validado"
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
