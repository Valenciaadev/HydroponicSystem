param([string]$Image = 'mariadb:10.6.23')

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$DatabaseRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$Container = $null
$Checks = 0

function Invoke-OmissionSql([string]$Sql, [string]$ExpectedError = '') {
    $output = $Sql | docker exec -i $Container mariadb -uroot -N -B 2>&1
    $code = $LASTEXITCODE
    $result = ($output | ForEach-Object { "$_" }) -join "`n"
    if ($ExpectedError) {
        if ($code -eq 0 -or $result -notmatch [regex]::Escape($ExpectedError)) {
            throw "Expected '$ExpectedError', got: $result"
        }
        $script:Checks++
        return
    }
    if ($code -ne 0) { throw "Disposable omission SQL failed: $result" }
    return $result
}

function Assert-OmissionSql([string]$Sql, [string]$Expected) {
    $actual = Invoke-OmissionSql "USE hydrobox; $Sql"
    if ($actual -cne $Expected) { throw "Expected '$Expected', got '$actual'" }
    $script:Checks++
}

foreach ($mode in @('fresh', 'upgrade')) {
    $marker = [guid]::NewGuid().ToString()
    $Container = 'hydrobox-omission-storage-' + $marker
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
            # Actual v10 CHECKs, not just a changed version row.
            $old = Get-Content (Join-Path $DatabaseRoot 'core/migrations/010_command_rejections.sql') -Raw
            $old = $old.Substring($old.IndexOf('ALTER TABLE'))
            $old = $old.Substring(0, $old.IndexOf('INSERT INTO'))
            Invoke-OmissionSql "USE hydrobox; $old DELETE FROM schema_versions WHERE version_number>=11;
                ALTER TABLE sync_ingest_events DROP CONSTRAINT sync_ingest_events_ck_payload_version,
                ADD CONSTRAINT sync_ingest_events_ck_payload_version CHECK(payload_version=1);
                ALTER TABLE sync_ingest_batches DROP CONSTRAINT sync_ingest_batches_ck_payload_version,
                ADD CONSTRAINT sync_ingest_batches_ck_payload_version CHECK(payload_version=1);" | Out-Null
            & (Join-Path $DatabaseRoot 'scripts/verify/verify-fresh-install.ps1') -ContainerName $Container -SchemaVersion 10
        }
        Invoke-OmissionSql @'
USE hydrobox;
INSERT INTO sync_ingest_batches(sync_ingest_batch_id,batch_uuid,site_key,device_key,payload_version,event_count,request_hash)
VALUES(1,'11000000-0000-4000-8000-000000000001','site_main','edge_main',1,2,REPEAT('b',64));
INSERT INTO sync_ingest_events(sync_ingest_batch_id,event_uuid,site_key,device_key,source_sequence,event_type,payload_version,occurred_at,aggregate_type,aggregate_key,event_payload,event_hash)
VALUES(1,'11000000-0000-4000-8000-000000000002','site_main','edge_main',1,'device.health_reported',1,'2026-11-04 14:30:01.000001','device','edge_main','{"original":true}',REPEAT('a',64));
INSERT INTO sync_event_receipts(sync_ingest_batch_id,sync_ingest_event_id,event_uuid,site_key,device_key,event_hash,status_key,error_code,received_at)
SELECT sync_ingest_batch_id,sync_ingest_event_id,event_uuid,site_key,device_key,event_hash,'accepted',NULL,'2026-11-04 14:30:02.000001' FROM sync_ingest_events;
'@ | Out-Null
        $history = 'SELECT b.batch_uuid,b.payload_version,b.request_hash,e.event_uuid,e.event_payload,e.event_hash,e.occurred_at,r.status_key,r.received_at FROM sync_ingest_batches b JOIN sync_ingest_events e USING(sync_ingest_batch_id) JOIN sync_event_receipts r USING(sync_ingest_event_id);'
        $before = Invoke-OmissionSql "USE hydrobox; $history"
        $batch = "INSERT INTO sync_ingest_batches(batch_uuid,site_key,device_key,payload_version,event_count,request_hash) VALUES(UUID(),'site_main','edge_main',2,1,REPEAT('c',64));"
        $event = "INSERT INTO sync_ingest_events(sync_ingest_batch_id,event_uuid,site_key,device_key,source_sequence,event_type,payload_version,occurred_at,aggregate_type,aggregate_key,event_payload,event_hash) VALUES(1,UUID(),'site_main','edge_main',2,'automation.occurrence_omitted',1,'2026-11-04 14:30:01.000001','automation_execution','synthetic','{}',REPEAT('d',64));"
        if ($mode -eq 'upgrade') {
            Invoke-OmissionSql "USE hydrobox; $batch" 'sync_ingest_batches_ck_payload_version'
            Invoke-OmissionSql "USE hydrobox; $event" 'sync_ingest_events_ck_event_type_aggregate'
            Invoke-OmissionSql (Get-Content (Join-Path $DatabaseRoot 'core/migrations/011_automation_omissions.sql') -Raw) | Out-Null
        }
        $expectedVersion = if ($mode -eq 'upgrade') { "11`t11" } else { "12`t12" }
        Assert-OmissionSql 'SELECT COUNT(*),MAX(version_number) FROM schema_versions;' $expectedVersion
        Assert-OmissionSql $history $before
        Invoke-OmissionSql "USE hydrobox; $batch $event" | Out-Null
        Assert-OmissionSql 'SELECT COUNT(*),MAX(occurred_at) FROM sync_ingest_events;' "2`t2026-11-04 14:30:01.000001"
        Invoke-OmissionSql ("USE hydrobox; " + $batch.Replace(',2,1,', ',3,1,')) 'sync_ingest_batches_ck_payload_version'
        Invoke-OmissionSql ("USE hydrobox; " + $event.Replace("2,'automation.occurrence_omitted',1", "3,'device.health_reported',2").Replace("'automation_execution'", "'device'")) 'sync_ingest_events_ck_payload_version'
        Invoke-OmissionSql ("USE hydrobox; " + $event.Replace("2,'automation.occurrence_omitted'", "3,'automation.occurrence_omitted'").Replace("'automation_execution'", "'command'")) 'sync_ingest_events_ck_event_type_aggregate'
        Invoke-OmissionSql ("USE hydrobox; " + $event.Replace("2,'automation.occurrence_omitted'", "3,'unknown.event'")) 'sync_ingest_events_ck_event_type_aggregate'
        Assert-OmissionSql 'SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=''hydrobox'' AND TABLE_TYPE=''BASE TABLE'';' '34'
        Assert-OmissionSql 'SELECT COUNT(*) FROM actuator_commands;' '0'
        Assert-OmissionSql 'SELECT COUNT(*) FROM sync_outbox;' '0'
        Assert-OmissionSql 'SELECT COUNT(*) FROM automation_executions;' '0'
        Write-Host "PASS: automation omissions $mode; cumulative checks $Checks"
    } finally {
        if ($created) {
            $owned = docker inspect -f '{{ index .Config.Labels "hydrobox.test-marker" }}' $Container
            if ($LASTEXITCODE -ne 0 -or $owned -ne $marker -or $Container -notmatch '^hydrobox-omission-storage-[0-9a-f-]{36}$') {
                throw 'Container ownership check failed; preserving container.'
            }
            docker rm -f -v $Container | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "Cannot remove own disposable container $Container" }
        }
    }
}
Write-Host "PASS: Core12 fresh omissions and real Core10-to-11 upgrade ($Checks checks)."
