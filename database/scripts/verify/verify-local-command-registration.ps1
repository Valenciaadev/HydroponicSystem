param([string]$Image = 'mariadb:10.6.23')

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$DatabaseRoot = Join-Path $RepoRoot 'database'
$Container = $null
$Checks = 0

function Invoke-TestSql([string]$Sql, [string]$ExpectedError = '') {
    $output = $Sql | docker exec -i $Container mariadb -uroot -N -B 2>&1
    $code = $LASTEXITCODE
    $result = ($output | ForEach-Object { "$_" }) -join "`n"
    if ($ExpectedError) {
        if ($code -eq 0 -or $result -notmatch [regex]::Escape($ExpectedError)) {
            throw "Expected SQL rejection '$ExpectedError', got: $result"
        }
        $script:Checks++
        return
    }
    if ($code -ne 0) { throw "Temporary SQL failed: $result" }
    return $result
}

function Assert-TestSql([string]$Sql, [string]$Expected) {
    $actual = Invoke-TestSql "USE hydrobox; $Sql"
    if ($actual -cne $Expected) { throw "Expected '$Expected', got '$actual'" }
    $script:Checks++
}

function Canonical-Fixture($Value) {
    # ConvertFrom-Json may materialize fixture UTC strings as DateTime in pwsh.
    # Preserve the contract's exact three fractional digits when serializing.
    if ($Value -is [datetime]) {
        return $Value.ToUniversalTime().ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'")
    }
    if ($Value -is [System.Collections.IDictionary]) {
        $result = [ordered]@{}
        foreach ($key in @($Value.Keys | Sort-Object -CaseSensitive)) {
            $result[$key] = Canonical-Fixture $Value[$key]
        }
        return $result
    }
    return $Value
}

$fixture = (Get-Content (Join-Path $RepoRoot 'protocol/local-command/v1/golden_registrations.json') -Raw |
    ConvertFrom-Json -AsHashtable).valid[0]
$body = Canonical-Fixture $fixture.registration | ConvertTo-Json -Depth 10 -Compress
$hash = $fixture.intent_hash
$ReceiptInsert = "INSERT INTO local_command_registrations (actuator_command_id, site_key, device_key, intent_hash, intent_payload, registered_at)"
$LocalValues = "(802, 'university-lab', 'edge_main', '$hash', '$body', '2026-10-24 12:01:00.123')"

foreach ($mode in @('fresh', 'upgrade')) {
    $Container = 'hydrobox-local-registration-' + $mode + '-' + [guid]::NewGuid().ToString('N').Substring(0, 10)
    $created = $false
    try {
        # No host ports, persistent mounts, secrets, or real DB. All data disposable.
        docker run -d --name $Container --network none -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 $Image | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Cannot create isolated MariaDB.' }
        $created = $true
        $ready = $false
        for ($i = 0; $i -lt 60; $i++) {
            $state = docker exec $Container mariadb -uroot -N -B -e 'SELECT @@port, @@skip_networking;' 2>$null
            if ($LASTEXITCODE -eq 0 -and $state -eq "3306`t0") { $ready = $true; break }
            Start-Sleep -Seconds 1
        }
        if (-not $ready) { throw 'MariaDB did not become ready.' }
        & (Join-Path $DatabaseRoot 'scripts/install/install-core.ps1') -ContainerName $Container

        if ($mode -eq 'upgrade') {
            # Reconstruct v7 exactly from current fresh DDL before applying 008.
            Invoke-TestSql @'
USE hydrobox;
DROP TRIGGER authority_changes_bu_immutable;
DROP TRIGGER authority_changes_bd_immutable;
DROP TRIGGER command_authority_bu_immutable;
DROP TRIGGER command_authority_bd_immutable;
DROP TRIGGER command_authority_bi_central;
DROP TRIGGER actuator_commands_bu_authority;
DROP TABLE command_authority_preconditions, control_authority_heads, control_authority_changes;
DELETE FROM schema_versions WHERE version_number >= 9;
DROP TRIGGER local_command_registrations_bu_immutable;
DROP TRIGGER local_command_registrations_bd_immutable;
DROP TRIGGER actuator_commands_bu_origin;
DROP TABLE local_command_registrations;
ALTER TABLE actuator_commands DROP CONSTRAINT actuator_commands_ck_origin,
    DROP INDEX actuator_commands_uq_id_origin, DROP COLUMN origin_key;
DELETE FROM schema_versions WHERE version_number = 8;
INSERT INTO actuator_commands
 (actuator_command_id, command_uuid, actuator_id, command_key, target_state, requested_at, expires_at)
SELECT 800, '80000000-0000-4000-8000-000000000000', actuator_id, 'set_state', 0,
 '2026-10-23 12:00:00.000000', '2026-10-23 12:00:05.000000' FROM actuators WHERE actuator_key = 'fan';
INSERT INTO sync_outbox (event_uuid, event_type, aggregate_type, aggregate_key, source_key, payload_version, payload, occurred_at)
VALUES ('80000000-0000-4000-8000-000000000000', 'mqtt.command.requested', 'actuator_command',
 '80000000-0000-4000-8000-000000000000', 'web', 1, '{"preserve":true}', '2026-10-23 12:00:00.000000');
'@ | Out-Null
            Assert-TestSql "SELECT MAX(version_number), (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME='actuator_commands' AND COLUMN_NAME='origin_key') FROM schema_versions;" "7`t0"
            Invoke-TestSql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/008_local_command_registration.sql') -Raw) | Out-Null
            Invoke-TestSql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/009_control_authority.sql') -Raw) | Out-Null
            Invoke-TestSql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/010_command_rejections.sql') -Raw) | Out-Null
            Invoke-TestSql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/011_automation_omissions.sql') -Raw) | Out-Null
            Invoke-TestSql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/012_timed_automation_omissions.sql') -Raw) | Out-Null
            Assert-TestSql "SELECT origin_key, status_key, target_state, requested_at, expires_at FROM actuator_commands WHERE actuator_command_id=800;" "central`tpending`t0`t2026-10-23 12:00:00.000000`t2026-10-23 12:00:05.000000"
            Assert-TestSql "SELECT payload, status_key, attempt_count FROM sync_outbox;" ('{"preserve":true}' + "`tpending`t0")
            Invoke-TestSql 'USE hydrobox; DELETE FROM sync_outbox; DELETE FROM actuator_commands WHERE actuator_command_id=800;' | Out-Null
        }

        & (Join-Path $DatabaseRoot 'scripts/verify/verify-fresh-install.ps1') -ContainerName $Container
        Assert-TestSql "SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA='hydrobox' AND TRIGGER_NAME IN ('local_command_registrations_bu_immutable', 'local_command_registrations_bd_immutable', 'actuator_commands_bu_origin');" '3'
        Assert-TestSql "SELECT SHA2('$body', 256);" $hash
        Invoke-TestSql @"
USE hydrobox;
INSERT INTO actuator_commands (actuator_command_id, command_uuid, actuator_id, origin_key, command_key, target_state, status_key, requested_at, expires_at)
SELECT 801, '80000000-0000-4000-8000-000000000001', actuator_id, 'central', 'set_state', 0, 'pending', '2026-10-24 12:00:00', '2099-01-01' FROM actuators WHERE actuator_key='fan';
INSERT INTO actuator_commands (actuator_command_id, command_uuid, actuator_id, origin_key, command_key, target_state, status_key, requested_at, expires_at)
SELECT 802, 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', actuator_id, 'edge_local', 'set_state', 1, 'pending', '2026-10-24 12:00:00', '2026-10-24 12:00:05' FROM actuators WHERE actuator_key='fan';
INSERT INTO actuator_commands (actuator_command_id, command_uuid, actuator_id, origin_key, command_key, target_state, status_key, requested_at, expires_at)
SELECT 803, '80000000-0000-4000-8000-000000000003', actuator_id, 'edge_local', 'set_state', 1, 'sent', '2026-10-24 12:00:00', '2099-01-01' FROM actuators WHERE actuator_key='fan';
$ReceiptInsert VALUES $LocalValues;
"@ | Out-Null
        Assert-TestSql 'SELECT site_key, device_key, intent_hash, registered_at FROM local_command_registrations;' "university-lab`tedge_main`t$hash`t2026-10-24 12:01:00.123"
        Assert-TestSql "SELECT GROUP_CONCAT(actuator_command_id) FROM actuator_commands WHERE origin_key='central' AND status_key IN ('pending','sent') AND expires_at>'2026-10-24';" '801'
        Assert-TestSql "SELECT desired_state, reported_state IS NULL, (SELECT COUNT(*) FROM sync_outbox) FROM actuator_states JOIN actuators USING(actuator_id) WHERE actuator_key='fan';" "0`t1`t0"
        Invoke-TestSql "USE hydrobox; UPDATE actuator_commands SET origin_key='central' WHERE actuator_command_id=802;" 'origin is immutable'
        Invoke-TestSql "USE hydrobox; UPDATE actuator_commands SET origin_key='edge_local' WHERE actuator_command_id=801;" 'origin is immutable'
        Invoke-TestSql "USE hydrobox; UPDATE actuator_commands SET target_state=0 WHERE actuator_command_id=802;" 'local command intent is immutable'
        Invoke-TestSql "USE hydrobox; UPDATE local_command_registrations SET registered_at='2099-01-01';" 'are immutable'
        Invoke-TestSql 'USE hydrobox; DELETE FROM local_command_registrations;' 'are immutable'
        Invoke-TestSql 'USE hydrobox; DELETE FROM actuator_commands WHERE actuator_command_id=802;' 'local_command_registrations_fk_origin'
        Invoke-TestSql "USE hydrobox; $ReceiptInsert VALUES $LocalValues;" 'Duplicate entry'
        Invoke-TestSql "USE hydrobox; $ReceiptInsert VALUES (801,'university-lab','edge_main','$hash','$body','2026-10-24');" 'local_command_registrations_fk_origin'
        Invoke-TestSql "USE hydrobox; $ReceiptInsert VALUES (803,'university-lab','edge_main',REPEAT('0',64),'$body','2026-10-24');" 'local_command_registrations_ck_hash'
        Invoke-TestSql "USE hydrobox; $ReceiptInsert VALUES (803,'university-lab','edge_main',SHA2('[]',256),'[]','2026-10-24');" 'local_command_registrations_ck_payload'
        Invoke-TestSql "USE hydrobox; $ReceiptInsert VALUES (803,'university-lab','edge_main',SHA2('invalid',256),'invalid','2026-10-24');" 'local_command_registrations_ck_payload'
        Invoke-TestSql "USE hydrobox; $ReceiptInsert VALUES (803,'bad site','edge_main','$hash','$body','2026-10-24');" 'local_command_registrations_ck_site'
        Invoke-TestSql "USE hydrobox; $ReceiptInsert VALUES (803,'university-lab',CONCAT('edge_main',CHAR(10)),'$hash','$body','2026-10-24');" 'local_command_registrations_ck_device'
        Invoke-TestSql @"
USE hydrobox;
START TRANSACTION;
INSERT INTO actuator_commands (actuator_command_id, command_uuid, actuator_id, origin_key, command_key, target_state)
SELECT 804, '80000000-0000-4000-8000-000000000004', actuator_id, 'edge_local', 'set_state', 1 FROM actuators WHERE actuator_key='fan';
$ReceiptInsert VALUES (804,'university-lab','edge_main',REPEAT('0',64),'$body','2026-10-24');
COMMIT;
"@ 'local_command_registrations_ck_hash'
        Assert-TestSql 'SELECT COUNT(*) FROM actuator_commands WHERE actuator_command_id=804;' '0'
        # Evidence may advance without erasing provenance or retiming the receipt.
        Invoke-TestSql "USE hydrobox; UPDATE actuator_commands SET status_key='acknowledged', acknowledged_at='2026-10-24 12:00:01' WHERE actuator_command_id=802;" | Out-Null
        Assert-TestSql 'SELECT COUNT(*), MIN(registered_at) FROM local_command_registrations;' "1`t2026-10-24 12:01:00.123"
        Write-Host "PASS: local command storage $mode; cumulative checks $Checks"
    }
    finally {
        if ($created) {
            # MariaDB's image declares an anonymous data volume: remove only
            # the volume attached to this newly-created disposable container.
            docker rm -f -v $Container | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "Cannot remove own temporary container $Container" }
        }
    }
}
Write-Host "PASS: local command storage fresh + v7 upgrade ($Checks checks)"
