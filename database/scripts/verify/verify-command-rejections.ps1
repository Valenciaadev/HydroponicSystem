param([string]$Image = 'mariadb:10.6.23')

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$DatabaseRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$Container = $null
$Checks = 0

function Invoke-RejectionSql([string]$Sql, [string]$ExpectedError = '') {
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
    if ($code -ne 0) { throw "Disposable rejection SQL failed: $result" }
    return $result
}

function Assert-RejectionSql([string]$Sql, [string]$Expected) {
    $actual = Invoke-RejectionSql "USE hydrobox; $Sql"
    if ($actual -cne $Expected) { throw "Expected '$Expected', got '$actual'" }
    $script:Checks++
}

# Exact pre-v10 CHECK, not a version-number-only downgrade of the fresh schema.
$OldCheck = @'
ALTER TABLE sync_ingest_events DROP CONSTRAINT sync_ingest_events_ck_event_type_aggregate,
ADD CONSTRAINT sync_ingest_events_ck_event_type_aggregate CHECK (
 (event_type='telemetry.measurement_captured' AND aggregate_type='measurement')
 OR (event_type IN ('command.received','command.accepted','command.completed','command.failed') AND aggregate_type='command')
 OR (event_type='actuator.state_reported' AND aggregate_type='actuator')
 OR (event_type='dosing_request.received' AND aggregate_type='dosing_request')
 OR (event_type='nutrient.applied' AND aggregate_type='nutrient_application')
 OR (event_type='device.health_reported' AND aggregate_type='device'));
DELETE FROM schema_versions WHERE version_number>=10;
ALTER TABLE sync_ingest_events DROP CONSTRAINT sync_ingest_events_ck_payload_version,
ADD CONSTRAINT sync_ingest_events_ck_payload_version CHECK(payload_version=1);
ALTER TABLE sync_ingest_batches DROP CONSTRAINT sync_ingest_batches_ck_payload_version,
ADD CONSTRAINT sync_ingest_batches_ck_payload_version CHECK(payload_version=1);
'@
$Insert = @'
INSERT INTO sync_ingest_events
 (sync_ingest_batch_id,event_uuid,site_key,device_key,source_sequence,event_type,payload_version,occurred_at,aggregate_type,aggregate_key,event_payload,event_hash)
VALUES
'@
function Event-Values([string]$Type, [string]$Aggregate, [int]$Sequence) {
    return "(1,UUID(),'site_main','edge_main',$Sequence,'$Type',1,'2026-10-25 12:00:00.123456','$Aggregate','synthetic','{}',REPEAT('a',64))"
}

foreach ($mode in @('fresh', 'upgrade')) {
    $marker = [guid]::NewGuid().ToString()
    $Container = 'hydrobox-rejection-storage-' + $marker
    $created = $false
    try {
        docker run -d --rm --name $Container --network none --label "hydrobox.test-marker=$marker" `
            --tmpfs /var/lib/mysql:rw,size=512m -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 $Image | Out-Null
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
        & (Join-Path $DatabaseRoot 'scripts/verify/verify-fresh-install.ps1') -ContainerName $Container
        if ($mode -eq 'upgrade') {
            Invoke-RejectionSql "USE hydrobox; $OldCheck" | Out-Null
            & (Join-Path $DatabaseRoot 'scripts/verify/verify-fresh-install.ps1') -ContainerName $Container -SchemaVersion 9
        }
        Invoke-RejectionSql @'
USE hydrobox;
INSERT INTO sync_ingest_batches(sync_ingest_batch_id,batch_uuid,site_key,device_key,payload_version,event_count,request_hash)
VALUES(1,UUID(),'site_main','edge_main',1,100,REPEAT('b',64));
'@ | Out-Null
        $pairs = @(
            @('telemetry.measurement_captured','measurement'), @('command.received','command'),
            @('command.accepted','command'), @('command.completed','command'), @('command.failed','command'),
            @('actuator.state_reported','actuator'), @('dosing_request.received','dosing_request'),
            @('nutrient.applied','nutrient_application'), @('device.health_reported','device')
        )
        $sequence = 0
        foreach ($pair in $pairs) {
            $sequence++
            Invoke-RejectionSql "USE hydrobox; $Insert $(Event-Values $pair[0] $pair[1] $sequence);" | Out-Null
        }
        $before = Invoke-RejectionSql "USE hydrobox; SELECT event_uuid,event_type,aggregate_type,event_hash,occurred_at FROM sync_ingest_events ORDER BY source_sequence;"
        $rejection = "$Insert $(Event-Values 'command.rejected' 'command' 10);"
        if ($mode -eq 'upgrade') {
            Invoke-RejectionSql "USE hydrobox; $rejection" 'sync_ingest_events_ck_event_type_aggregate'
            Invoke-RejectionSql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/010_command_rejections.sql') -Raw) | Out-Null
            Assert-RejectionSql 'SELECT COUNT(*),MAX(version_number) FROM schema_versions;' "10`t10"
            Assert-RejectionSql 'SELECT event_uuid,event_type,aggregate_type,event_hash,occurred_at FROM sync_ingest_events ORDER BY source_sequence;' $before
        }
        Invoke-RejectionSql "USE hydrobox; $rejection" | Out-Null
        Assert-RejectionSql "SELECT COUNT(*),MAX(occurred_at) FROM sync_ingest_events;" "10`t2026-10-25 12:00:00.123456"
        foreach ($pair in $pairs + ,@('command.rejected','command')) {
            Invoke-RejectionSql "USE hydrobox; $Insert $(Event-Values $pair[0] 'invalid' 11);" 'sync_ingest_events_ck_event_type_aggregate'
        }
        Invoke-RejectionSql "USE hydrobox; $Insert $(Event-Values 'unknown.event' 'command' 11);" 'sync_ingest_events_ck_event_type_aggregate'
        Invoke-RejectionSql "USE hydrobox; $Insert $(Event-Values 'command.rejected' 'command' 0);" 'sync_ingest_events_ck_source_sequence'
        Assert-RejectionSql 'SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=''hydrobox'' AND TABLE_TYPE=''BASE TABLE'';' '34'
        Assert-RejectionSql 'SELECT COUNT(*) FROM actuator_commands;' '0'
        Assert-RejectionSql 'SELECT COUNT(*) FROM sync_outbox;' '0'
        Write-Host "PASS: command rejection storage $mode; cumulative checks $Checks"
    } finally {
        if ($created) {
            $owned = docker inspect -f '{{ index .Config.Labels "hydrobox.test-marker" }}' $Container
            if ($LASTEXITCODE -ne 0 -or $owned -ne $marker -or $Container -notmatch '^hydrobox-rejection-storage-[0-9a-f-]{36}$') {
                throw 'Container ownership check failed; preserving container.'
            }
            docker rm -f -v $Container | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "Cannot remove own disposable container $Container" }
        }
    }
}
Write-Host "PASS: current fresh Core and real old-CHECK v9 upgrade ($Checks checks)."
