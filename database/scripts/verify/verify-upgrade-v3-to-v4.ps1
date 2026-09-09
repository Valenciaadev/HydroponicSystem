param(
    [string]$Image = "mariadb:10.6.23",
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$DatabaseRoot = Join-Path $RepoRoot "database"
$Migration003 = Join-Path $DatabaseRoot "core\migrations\003_automation_scheduling.sql"
$Migration004 = Join-Path $DatabaseRoot "core\migrations\004_api_control_intents.sql"

foreach ($RequiredPath in @($Migration003, $Migration004)) {
    if (-not (Test-Path $RequiredPath)) {
        throw "No existe el recurso requerido: $RequiredPath"
    }
}

$TestContainer = (
    "hydrobox-db-v4-upgrade-test-" +
    (Get-Date -Format "yyyyMMddHHmmss") + "-" +
    ([guid]::NewGuid().ToString("N").Substring(0, 6))
)
$ContainerCreated = $false
$Succeeded = $false

function Invoke-ContainerSqlFile {
    param([Parameter(Mandatory = $true)][string]$Path)

    Write-Host ">>> Ejecutando: $([System.IO.Path]::GetRelativePath($RepoRoot, $Path))"
    Get-Content $Path -Raw |
        docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) {
        throw "Falló el archivo SQL: $Path"
    }
}

function Invoke-SortedSqlDirectory {
    param([Parameter(Mandatory = $true)][string]$Path)

    if (-not (Test-Path $Path)) { return }
    foreach ($File in @(
        Get-ChildItem $Path -File -Filter "*.sql" |
            Where-Object { $_.Name -ne "01_sync_event_receipts_immutable.sql" } |
            Sort-Object Name
    )) {
        Invoke-ContainerSqlFile -Path $File.FullName
    }
}

try {
    Write-Host ""
    Write-Host "============================================"
    Write-Host " HydroBox DB - Upgrade aislado v3 -> v4"
    Write-Host "============================================"
    Write-Host "Contenedor: $TestContainer"

    docker run -d --name $TestContainer -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 $Image |
        Out-Null
    if ($LASTEXITCODE -ne 0) { throw "No fue posible crear el contenedor temporal." }
    $ContainerCreated = $true

    $ready = $false
    for ($i = 1; $i -le 60; $i++) {
        $state = docker exec $TestContainer mariadb -uroot -N -B `
            -e "SELECT @@port, @@skip_networking;" 2>$null
        if ($LASTEXITCODE -eq 0 -and $state -eq "3306`t0") {
            $ready = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw "MariaDB no estuvo lista después de 60 segundos." }

    Write-Host "=== Construyendo baseline Core v3 ==="
    Invoke-ContainerSqlFile -Path (Join-Path $DatabaseRoot "scripts\init\00_create_database.sql")

    $V2TableFiles = @(
        Get-ChildItem (Join-Path $DatabaseRoot "core\ddl\tables") -File -Filter "*.sql" |
            Where-Object { $_.BaseName -match '^(\d+)_' -and [int]$Matches[1] -le 17 } |
            Sort-Object Name
    )
    if ($V2TableFiles.Count -ne 17) {
        throw "Baseline v2 inesperado: $($V2TableFiles.Count) tablas."
    }
    foreach ($File in $V2TableFiles) { Invoke-ContainerSqlFile -Path $File.FullName }

    # El DDL fresh actual ya contiene la columna v4. Se retira únicamente
    # dentro de este contenedor efímero para reconstruir fielmente Core v3.
    $V3CompatibilitySql = @"
USE ``hydrobox``;
ALTER TABLE ``actuator_commands``
    DROP INDEX ``actuator_commands_uq_id_actuator``;
ALTER TABLE ``nutrient_applications``
    DROP CONSTRAINT ``nutrient_applications_ck_evidence_basis``,
    DROP INDEX ``nutrient_applications_uq_id_nutrient_actuator``,
    DROP COLUMN ``evidence_basis``;
"@
    $V3CompatibilitySql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible reconstruir el DDL Core v3." }

    foreach ($RelativeDirectory in @(
        "core\ddl\functions", "core\ddl\procedures", "core\ddl\triggers",
        "core\ddl\views", "core\dml\catalogs"
    )) {
        Invoke-SortedSqlDirectory -Path (Join-Path $DatabaseRoot $RelativeDirectory)
    }
    Invoke-ContainerSqlFile -Path (Join-Path $DatabaseRoot "core\dml\seeds\01_actuator_states.sql")

    $V2Versions = @"
USE ``hydrobox``;
INSERT INTO ``schema_versions`` (``version_number``, ``version_key``, ``description``)
VALUES
    (1, 'core-v2-initial', 'Versión inicial del esquema Core de HydroBox v2.'),
    (2, 'core-v2-single-active-cycle', 'Garantiza un único ciclo de cultivo activo en HydroBox.');
"@
    $V2Versions | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible registrar Core v2." }

    Invoke-ContainerSqlFile -Path $Migration003

    $FixtureSql = @"
USE ``hydrobox``;
SET @fan_id = (SELECT actuator_id FROM actuators WHERE actuator_key = 'fan');
INSERT INTO automation_rules
    (rule_uuid, name, actuator_id, action_key, target_state, is_enabled)
VALUES
    ('44444444-4444-4444-8444-444444444444', 'Upgrade fixture', @fan_id,
     'set_state', 1, 0);
SET @rule_id = LAST_INSERT_ID();
INSERT INTO automation_schedules
    (automation_rule_id, schedule_type, once_at_utc, misfire_grace_seconds)
VALUES
    (@rule_id, 'once', UTC_TIMESTAMP(6) + INTERVAL 1 DAY, 300);
"@
    $FixtureSql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible crear el fixture Core v3." }

    $PreUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM hydrobox.automation_rules);"
    if ($LASTEXITCODE -ne 0 -or $PreUpgrade -ne "3`t1") {
        throw "El baseline previo no corresponde a Core v3."
    }

    Write-Host "=== Aplicando migration 004 ==="
    Invoke-ContainerSqlFile -Path $Migration004

    $PostUpgrade = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT MAX(version_number) FROM hydrobox.schema_versions), (SELECT version FROM hydrobox.automation_rules WHERE rule_uuid='44444444-4444-4444-8444-444444444444'), (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME='dosing_requests');"
    if ($LASTEXITCODE -ne 0 -or $PostUpgrade -ne "4`t1`t1") {
        throw "Migration 004 no preservó la regla o no creó Core v4 correctamente."
    }

    $CleanupSql = @"
USE ``hydrobox``;
DELETE s FROM automation_schedules s
INNER JOIN automation_rules r ON r.automation_rule_id = s.automation_rule_id
WHERE r.rule_uuid = '44444444-4444-4444-8444-444444444444';
DELETE FROM automation_rules
WHERE rule_uuid = '44444444-4444-4444-8444-444444444444';
"@
    $CleanupSql | docker exec -i $TestContainer sh -lc 'mariadb -uroot'
    if ($LASTEXITCODE -ne 0) { throw "No fue posible limpiar el fixture." }

    $CleanState = docker exec $TestContainer mariadb -uroot -N -B -e `
        "SELECT (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_TYPE='BASE TABLE'), (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_TYPE='VIEW'), (SELECT COUNT(*) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM hydrobox.automation_rules), (SELECT COUNT(*) FROM hydrobox.dosing_requests);"
    if ($LASTEXITCODE -ne 0 -or $CleanState -ne "22`t1`t4`t0`t0") {
        throw "Core v4 no quedó íntegro o limpio después del upgrade."
    }

    docker exec $TestContainer mariadb-check -uroot --check --databases hydrobox |
        Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "mariadb-check detectó un problema en Core v4."
    }
    $Succeeded = $true

    Write-Host ""
    Write-Host "============================================"
    Write-Host " Upgrade Core v3 -> v4 validado"
    Write-Host "============================================"
}
finally {
    if ($ContainerCreated) {
        if (-not $Succeeded -and $KeepContainerOnFailure) {
            Write-Host "Contenedor de diagnóstico conservado:"
            Write-Host $TestContainer
        }
        else {
            Write-Host "Eliminando contenedor temporal de upgrade..."
            docker rm -f $TestContainer 2>$null | Out-Null
            Write-Host "OK: contenedor temporal eliminado."
        }
    }
}
