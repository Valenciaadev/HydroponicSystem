param(
    [string]$Image = "mariadb:10.6.23",
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$DatabaseRoot = Join-Path $RepoRoot "database"
$Migration006 = Join-Path $DatabaseRoot "core\migrations\006_alerts_notifications.sql"

foreach ($RequiredPath in @($Migration006)) {
    if (-not (Test-Path $RequiredPath)) {
        throw "No existe el recurso requerido: $RequiredPath"
    }
}

$TestContainer = (
    "hydrobox-db-v5-v6-test-" + (Get-Date -Format "yyyyMMddHHmmss") + "-" +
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
        Invoke-ContainerSqlFile -Path $File.FullName
    }
}

try {
    Write-Host "HydroBox Core - Upgrade v5 -> v6"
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

    $V5TableFiles = @(
        Get-ChildItem (Join-Path $DatabaseRoot "core\ddl\tables") -File -Filter "*.sql" |
            Where-Object { $_.BaseName -match '^(\d+)_' -and [int]$Matches[1] -le 25 } |
            Sort-Object Name
    )
    if ($V5TableFiles.Count -ne 25) {
        throw "Baseline v5 inesperado: $($V5TableFiles.Count) tablas."
    }
    foreach ($File in $V5TableFiles) { Invoke-ContainerSqlFile -Path $File.FullName }

    foreach ($RelativeDirectory in @(
        "core\ddl\functions", "core\ddl\procedures", "core\ddl\views",
        "core\dml\catalogs"
    )) {
        Invoke-SortedSqlDirectory -Path (Join-Path $DatabaseRoot $RelativeDirectory)
    }
    Invoke-ContainerSqlFile -Path (Join-Path $DatabaseRoot "core\dml\seeds\01_actuator_states.sql")

    $V5VersionsAndFixture = @"
USE ``hydrobox``;
INSERT INTO ``schema_versions`` (``version_number``, ``version_key``, ``description``)
VALUES
 (1, 'core-v2-initial', 'Versión inicial del esquema Core de HydroBox v2.'),
 (2, 'core-v2-single-active-cycle', 'Garantiza un único ciclo de cultivo activo en HydroBox.'),
 (3, 'core-v3-automation-scheduling', 'Agrega reglas, calendarios y ejecuciones de Automation.'),
 (4, 'core-v4-api-control-intents', 'Agrega versionado Automation e intenciones durables de dosificación.'),
 (5, 'core-v5-sync-ingest', 'Agrega batches, event log y receipts durables para Sync v1.');
INSERT INTO ``sync_outbox``
 (``event_uuid``, ``event_type``, ``aggregate_type``, ``aggregate_key``,
  ``source_key``, ``payload_version``, ``payload``, ``occurred_at``)
VALUES
 ('60000000-0000-4000-8000-000000000061', 'upgrade.fixture', 'device',
  'edge_main', 'web', 1, '{"preserve":true}', '2026-09-24 10:00:00.000000');
"@
    $V5VersionsAndFixture | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible construir el fixture Core v5." }

    $PreUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM hydrobox.sync_outbox WHERE event_uuid='60000000-0000-4000-8000-000000000061');"
    if ($LASTEXITCODE -ne 0 -or $PreUpgrade -ne "5`t1") {
        throw "El baseline previo no corresponde a Core v5."
    }

    Invoke-ContainerSqlFile -Path $Migration006

    $PostUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME IN ('alerts','alert_events','alert_acknowledgements','alert_notification_attempts')), (SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='hydrobox' AND TRIGGER_NAME LIKE 'alert_%_immutable'), (SELECT COUNT(*) FROM hydrobox.sync_outbox WHERE event_uuid='60000000-0000-4000-8000-000000000061');"
    if ($LASTEXITCODE -ne 0 -or $PostUpgrade -ne "6`t4`t6`t1") {
        throw "Migration 006 no creó Core v6 o no preservó el fixture."
    }

    $CleanupSql = @"
USE ``hydrobox``;
DELETE FROM ``sync_outbox`` WHERE ``event_uuid`` = '60000000-0000-4000-8000-000000000061';
"@
    $CleanupSql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible limpiar el fixture Core v5." }

    $CleanV6 = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_TYPE='BASE TABLE'), (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM hydrobox.sync_outbox), (SELECT COUNT(*) FROM hydrobox.alerts), (SELECT COUNT(*) FROM hydrobox.alert_events), (SELECT COUNT(*) FROM hydrobox.alert_acknowledgements), (SELECT COUNT(*) FROM hydrobox.alert_notification_attempts);"
    if ($LASTEXITCODE -ne 0 -or $CleanV6 -ne "29`t6`t0`t0`t0`t0`t0") {
        throw "Core v6 no quedo limpio despues del upgrade aislado."
    }
    $Succeeded = $true
    Write-Host "Upgrade Core v5 -> v6 validado"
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
