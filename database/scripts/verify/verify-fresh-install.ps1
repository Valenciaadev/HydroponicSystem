param(
    [string]$ContainerName = "hydrobox-mariadb-dev",
    [ValidateSet(7, 8, 9, 10, 11, 12)]
    [int]$SchemaVersion = 12
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$running = docker inspect `
    -f '{{.State.Running}}' `
    $ContainerName `
    2>$null

if (
    $LASTEXITCODE -ne 0 -or
    $running.Trim() -ne "true"
) {
    throw "El contenedor '$ContainerName' no existe o no está ejecutándose."
}

$ExpectedTables = if ($SchemaVersion -ge 9) { 34 } else { 23 + $SchemaVersion }
$LocalRegistrationMetric = if ($SchemaVersion -ge 8) {
    "UNION ALL SELECT 'local_command_registrations', COUNT(*), 0 FROM hydrobox.local_command_registrations"
} else { '' }
$AuthorityMetric = if ($SchemaVersion -ge 9) {
    @'
UNION ALL SELECT 'control_authority_changes', COUNT(*), 0 FROM hydrobox.control_authority_changes
UNION ALL SELECT 'control_authority_heads', COUNT(*), 0 FROM hydrobox.control_authority_heads
UNION ALL SELECT 'command_authority_preconditions', COUNT(*), 0 FROM hydrobox.command_authority_preconditions
'@
} else { '' }

$sql = @"
SELECT 'base_tables',
       COUNT(*),
       $ExpectedTables
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'hydrobox'
  AND TABLE_TYPE = 'BASE TABLE'

UNION ALL

SELECT 'views',
       COUNT(*),
       1
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'hydrobox'
  AND TABLE_TYPE = 'VIEW'

UNION ALL
SELECT 'roles', COUNT(*), 2
FROM hydrobox.roles

UNION ALL
SELECT 'user_statuses', COUNT(*), 3
FROM hydrobox.user_statuses

UNION ALL
SELECT 'users', COUNT(*), 0
FROM hydrobox.users

UNION ALL
SELECT 'user_profiles', COUNT(*), 0
FROM hydrobox.user_profiles

UNION ALL
SELECT 'crops', COUNT(*), 6
FROM hydrobox.crops

UNION ALL
SELECT 'crop_cycles', COUNT(*), 0
FROM hydrobox.crop_cycles

UNION ALL
SELECT 'sensors', COUNT(*), 6
FROM hydrobox.sensors

UNION ALL
SELECT 'crop_sensor_ranges', COUNT(*), 36
FROM hydrobox.crop_sensor_ranges

UNION ALL
SELECT 'measurement_batches', COUNT(*), 0
FROM hydrobox.measurement_batches

UNION ALL
SELECT 'measurement_values', COUNT(*), 0
FROM hydrobox.measurement_values

UNION ALL
SELECT 'actuators', COUNT(*), 6
FROM hydrobox.actuators

UNION ALL
SELECT 'actuator_states', COUNT(*), 6
FROM hydrobox.actuator_states

UNION ALL
SELECT 'actuator_commands', COUNT(*), 0
FROM hydrobox.actuator_commands

UNION ALL
SELECT 'nutrients', COUNT(*), 3
FROM hydrobox.nutrients

UNION ALL
SELECT 'nutrient_applications', COUNT(*), 0
FROM hydrobox.nutrient_applications

UNION ALL
SELECT 'sync_outbox', COUNT(*), 0
FROM hydrobox.sync_outbox

UNION ALL
SELECT 'schema_versions', COUNT(*), $SchemaVersion
FROM hydrobox.schema_versions

UNION ALL
SELECT 'automation_rules', COUNT(*), 0
FROM hydrobox.automation_rules

UNION ALL
SELECT 'automation_schedules', COUNT(*), 0
FROM hydrobox.automation_schedules

UNION ALL
SELECT 'automation_schedule_weekdays', COUNT(*), 0
FROM hydrobox.automation_schedule_weekdays

UNION ALL
SELECT 'automation_executions', COUNT(*), 0
FROM hydrobox.automation_executions

UNION ALL
SELECT 'dosing_requests', COUNT(*), 0
FROM hydrobox.dosing_requests

UNION ALL
SELECT 'sync_ingest_batches', COUNT(*), 0
FROM hydrobox.sync_ingest_batches

UNION ALL
SELECT 'sync_ingest_events', COUNT(*), 0
FROM hydrobox.sync_ingest_events

UNION ALL
SELECT 'sync_event_receipts', COUNT(*), 0
FROM hydrobox.sync_event_receipts

UNION ALL
SELECT 'alerts', COUNT(*), 0
FROM hydrobox.alerts

UNION ALL
SELECT 'alert_events', COUNT(*), 0
FROM hydrobox.alert_events

UNION ALL
SELECT 'alert_acknowledgements', COUNT(*), 0
FROM hydrobox.alert_acknowledgements

UNION ALL
SELECT 'alert_notification_attempts', COUNT(*), 0
FROM hydrobox.alert_notification_attempts

UNION ALL

SELECT 'smart_rules', COUNT(*), 0
FROM hydrobox.smart_rules

$LocalRegistrationMetric

$AuthorityMetric

UNION ALL

SELECT 'current_schema_version',
       COALESCE(MAX(version_number), 0),
       $SchemaVersion
FROM hydrobox.schema_versions;
"@

$MariaDbCommand = 'if [ -n "$MARIADB_ROOT_PASSWORD" ]; then exec mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" -N -B; else exec mariadb -uroot -N -B; fi'

$rows = $sql |
    docker exec -i $ContainerName `
        sh -lc $MariaDbCommand

if ($LASTEXITCODE -ne 0) {
    throw "No fue posible ejecutar las verificaciones."
}

$Results = @()
$Failures = @()

foreach ($row in $rows) {

    if ([string]::IsNullOrWhiteSpace($row)) {
        continue
    }

    $parts = $row -split "`t"

    if ($parts.Count -ne 3) {
        throw "Resultado inesperado: $row"
    }

    $metric = $parts[0]
    $actual = [int64]$parts[1]
    $expected = [int64]$parts[2]

    $status = if ($actual -eq $expected) {
        "OK"
    }
    else {
        "ERROR"
    }

    $Result = [PSCustomObject]@{
        Metric   = $metric
        Actual   = $actual
        Expected = $expected
        Status   = $status
    }

    $Results += $Result

    if ($status -eq "ERROR") {
        $Failures += $Result
    }
}

Write-Host ""
Write-Host "============================================"
Write-Host " HydroBox DB v2 - Verificación Fresh Install"
Write-Host "============================================"
Write-Host ""

$Results | Format-Table -AutoSize

if ($Failures.Count -gt 0) {
    Write-Host ""
    Write-Host "Fallaron $($Failures.Count) verificaciones."
    throw "Fresh install inválido."
}

Write-Host ""
Write-Host "=== mariadb-check ==="
Write-Host ""

$MariaDbCheckCommand = 'if [ -n "$MARIADB_ROOT_PASSWORD" ]; then exec mariadb-check -uroot -p"$MARIADB_ROOT_PASSWORD" --check --databases hydrobox; else exec mariadb-check -uroot --check --databases hydrobox; fi'

docker exec -i $ContainerName `
    sh -lc $MariaDbCheckCommand

if ($LASTEXITCODE -ne 0) {
    throw "mariadb-check detectó un problema."
}

Write-Host ""
Write-Host "============================================"
Write-Host " Fresh install validado correctamente"
Write-Host "============================================"
