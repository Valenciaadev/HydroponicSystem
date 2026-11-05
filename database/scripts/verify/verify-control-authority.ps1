param([string]$Image = 'mariadb:10.6.23')

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$DatabaseRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$Container = $null
$Checks = 0

function Invoke-AuthoritySql([string]$Sql, [string]$ExpectedError = '') {
    $output = $Sql | docker exec -i $Container mariadb -uroot -N -B 2>&1
    $code = $LASTEXITCODE
    $result = ($output | ForEach-Object { "$_" }) -join "`n"
    if ($ExpectedError) {
        if ($code -eq 0 -or $result -notmatch [regex]::Escape($ExpectedError)) {
            throw "Expected rejection '$ExpectedError', got: $result"
        }
        $script:Checks++
        return
    }
    if ($code -ne 0) { throw "Disposable authority SQL failed: $result" }
    return $result
}

function Assert-AuthoritySql([string]$Sql, [string]$Expected) {
    $actual = Invoke-AuthoritySql "USE hydrobox; $Sql"
    if ($actual -cne $Expected) { throw "Expected '$Expected', got '$actual'" }
    $script:Checks++
}

foreach ($mode in @('fresh', 'upgrade')) {
    $Container = 'hydrobox-authority-storage-' + $mode + '-' + [guid]::NewGuid().ToString('N')
    $created = $false
    try {
        docker run -d --name $Container --network none -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 $Image | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Cannot create isolated MariaDB.' }
        $created = $true
        $ready = $false
        for ($i = 0; $i -lt 60; $i++) {
            $state = docker exec $Container mariadb -uroot -N -B -e 'SELECT @@skip_networking;' 2>$null
            if ($LASTEXITCODE -eq 0 -and $state -eq '0') { $ready = $true; break }
            Start-Sleep -Seconds 1
        }
        if (-not $ready) { throw 'Disposable MariaDB did not become ready.' }
        & (Join-Path $DatabaseRoot 'scripts/install/install-core.ps1') -ContainerName $Container
        if ($mode -eq 'upgrade') {
            # Reconstruct v8 from fresh v9 only in this newly-created container.
            Invoke-AuthoritySql @'
USE hydrobox;
DROP TRIGGER authority_changes_bu_immutable;
DROP TRIGGER authority_changes_bd_immutable;
DROP TRIGGER command_authority_bu_immutable;
DROP TRIGGER command_authority_bd_immutable;
DROP TRIGGER command_authority_bi_central;
DROP TRIGGER actuator_commands_bu_authority;
DROP TABLE command_authority_preconditions, control_authority_heads, control_authority_changes;
DELETE FROM schema_versions WHERE version_number>=9;
'@ | Out-Null
            & (Join-Path $DatabaseRoot 'scripts/verify/verify-fresh-install.ps1') -ContainerName $Container -SchemaVersion 8
            Invoke-AuthoritySql @'
USE hydrobox;
INSERT INTO actuator_commands (actuator_command_id,command_uuid,actuator_id,command_key,target_state,requested_at,expires_at)
SELECT 900,'90000000-0000-4000-8000-000000000000',actuator_id,'set_state',1,'2026-10-24 12:00:00.123456','2026-10-24 12:01:00.654321' FROM actuators WHERE actuator_key='fan';
INSERT INTO sync_outbox (event_uuid,event_type,aggregate_type,aggregate_key,source_key,payload_version,payload,occurred_at)
VALUES ('90000000-0000-4000-8000-000000000000','mqtt.command.requested','actuator_command','90000000-0000-4000-8000-000000000000','web',1,'{"original":true}','2026-10-24');
'@ | Out-Null
            Invoke-AuthoritySql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/009_control_authority.sql') -Raw) | Out-Null
            Invoke-AuthoritySql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/010_command_rejections.sql') -Raw) | Out-Null
            Invoke-AuthoritySql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/011_automation_omissions.sql') -Raw) | Out-Null
            Invoke-AuthoritySql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/012_timed_automation_omissions.sql') -Raw) | Out-Null
            Assert-AuthoritySql 'SELECT COUNT(*) FROM control_authority_changes UNION ALL SELECT COUNT(*) FROM control_authority_heads UNION ALL SELECT COUNT(*) FROM command_authority_preconditions;' "0`n0`n0"
            Assert-AuthoritySql 'SELECT origin_key,status_key,target_state,requested_at,expires_at FROM actuator_commands WHERE actuator_command_id=900;' "central`tpending`t1`t2026-10-24 12:00:00.123456`t2026-10-24 12:01:00.654321"
            Assert-AuthoritySql 'SELECT payload,status_key,attempt_count FROM sync_outbox;' ('{"original":true}' + "`tpending`t0")
            Invoke-AuthoritySql 'USE hydrobox; DELETE FROM sync_outbox; DELETE FROM actuator_commands WHERE actuator_command_id=900;' | Out-Null
        }
        & (Join-Path $DatabaseRoot 'scripts/verify/verify-fresh-install.ps1') -ContainerName $Container
        # These SQL-layer fixtures test constraints, not the complete DTO validator.
        $insert = "INSERT INTO control_authority_changes(change_uuid,site_key,device_key,actuator_id,mode_key,change_hash,change_payload,registered_at) SELECT '90000000-0000-4000-8000-000000000001','site_main','edge_main',actuator_id,'automatic',SHA2('{}',256),'{}','2026-10-24 12:00:00.123' FROM actuators WHERE actuator_key='fan';"
        Invoke-AuthoritySql "USE hydrobox; $insert" | Out-Null
        Invoke-AuthoritySql "USE hydrobox; INSERT INTO control_authority_heads SELECT site_key,device_key,actuator_id,change_uuid FROM control_authority_changes;" | Out-Null
        Assert-AuthoritySql 'SELECT registered_at FROM control_authority_changes;' '2026-10-24 12:00:00.123'
        Invoke-AuthoritySql "USE hydrobox; UPDATE control_authority_changes SET registered_at='2099-01-01';" 'authority changes are immutable'
        Invoke-AuthoritySql 'USE hydrobox; DELETE FROM control_authority_changes;' 'authority changes are immutable'
        Invoke-AuthoritySql "USE hydrobox; INSERT INTO control_authority_heads SELECT 'other_site',device_key,actuator_id,change_uuid FROM control_authority_changes;" 'authority_head_fk_change'
        Invoke-AuthoritySql "USE hydrobox; UPDATE control_authority_heads SET change_uuid='90000000-0000-4000-8000-000000000099';" 'authority_head_fk_change'
        Invoke-AuthoritySql @'
USE hydrobox;
START TRANSACTION;
INSERT INTO actuator_commands (actuator_command_id,command_uuid,actuator_id,command_key,target_state)
SELECT 901,'90000000-0000-4000-8000-000000000002',actuator_id,'set_state',0 FROM actuators WHERE actuator_key='fan';
INSERT INTO command_authority_preconditions (actuator_command_id,actuator_id,site_key,device_key,change_uuid)
SELECT 901,actuator_id,'site_main','edge_main','90000000-0000-4000-8000-000000000099' FROM actuators WHERE actuator_key='fan';
COMMIT;
'@ 'command_authority_fk_change'
        Assert-AuthoritySql 'SELECT COUNT(*) FROM actuator_commands WHERE actuator_command_id=901;' '0'
        Invoke-AuthoritySql @'
USE hydrobox;
START TRANSACTION;
INSERT INTO actuator_commands (actuator_command_id,command_uuid,actuator_id,command_key,target_state)
SELECT 902,'90000000-0000-4000-8000-000000000003',actuator_id,'set_state',1 FROM actuators WHERE actuator_key='fan';
INSERT INTO command_authority_preconditions (actuator_command_id,actuator_id,site_key,device_key,change_uuid)
SELECT 902,actuator_id,site_key,device_key,change_uuid FROM control_authority_changes;
COMMIT;
'@ | Out-Null
        Invoke-AuthoritySql "USE hydrobox; UPDATE command_authority_preconditions SET device_key='other_edge';" 'command preconditions are immutable'
        Invoke-AuthoritySql 'USE hydrobox; DELETE FROM command_authority_preconditions;' 'command preconditions are immutable'
        Invoke-AuthoritySql 'USE hydrobox; UPDATE actuator_commands SET target_state=0 WHERE actuator_command_id=902;' 'fenced command intent is immutable'
        Invoke-AuthoritySql "USE hydrobox; UPDATE actuator_commands SET status_key='sent',sent_at=requested_at WHERE actuator_command_id=902;" | Out-Null
        Assert-AuthoritySql 'SELECT change_uuid FROM command_authority_preconditions;' '90000000-0000-4000-8000-000000000001'
        Assert-AuthoritySql 'SELECT COUNT(*) FROM sync_outbox;' '0'
        Write-Host "PASS: authority storage $mode; cumulative checks $Checks"
    } finally {
        if ($created) {
            # Only this exact test container and its own anonymous data volume.
            docker rm -f -v $Container | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "Cannot remove own disposable container $Container" }
        }
    }
}
Write-Host "PASS: authority storage fresh + v8 upgrade ($Checks checks)"
& (Join-Path $PSScriptRoot 'verify-command-rejections.ps1') -Image $Image
& (Join-Path $PSScriptRoot 'verify-automation-omissions.ps1') -Image $Image

& (Join-Path $PSScriptRoot 'verify-timed-automation-omissions.ps1') -Image $Image
