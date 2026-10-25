param(
    [string]$Image = "mariadb:10.6.23",
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (
    Resolve-Path (
        Join-Path $PSScriptRoot "..\..\.."
    )
).Path

$InstallScript = Join-Path `
    $RepoRoot `
    "database\scripts\install\install-core.ps1"

$FreshVerifyScript = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-fresh-install.ps1"

$UpgradeVerifyScript = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-upgrade-v2-to-v3.ps1"

$UpgradeV4VerifyScript = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-upgrade-v3-to-v4.ps1"

$UpgradeV5VerifyScript = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-upgrade-v4-to-v5.ps1"

$UpgradeV6VerifyScript = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-upgrade-v5-to-v6.ps1"

$UpgradeV7VerifyScript = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-upgrade-v6-to-v7.ps1"

$SchemaTest = Join-Path `
    $RepoRoot `
    "database\core\tests\schema\01_fresh_install_counts.sql"

$IntegrityRoot = Join-Path `
    $RepoRoot `
    "database\core\tests\integrity"

foreach ($RequiredPath in @(
    $InstallScript,
    $FreshVerifyScript,
    $UpgradeVerifyScript,
    $UpgradeV4VerifyScript,
    $UpgradeV5VerifyScript,
    $UpgradeV6VerifyScript,
    $UpgradeV7VerifyScript,
    $SchemaTest,
    $IntegrityRoot
)) {
    if (-not (Test-Path $RequiredPath)) {
        throw "No existe el recurso requerido: $RequiredPath"
    }
}

$TestContainer = (
    "hydrobox-db-v2-core-test-" +
    (Get-Date -Format "yyyyMMddHHmmss") +
    "-" +
    ([guid]::NewGuid().ToString("N").Substring(0, 6))
)

$ContainerCreated = $false
$Succeeded = $false

function Get-RelativeRepoPath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    return [System.IO.Path]::GetRelativePath(
        $RepoRoot,
        $Path
    )
}

function Invoke-ContainerSqlFile {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $output = Get-Content $Path -Raw |
        docker exec -i $TestContainer `
            sh -lc 'mariadb -uroot -N -B' `
            2>&1

    $exitCode = $LASTEXITCODE

    return [PSCustomObject]@{
        ExitCode = $exitCode
        Output   = @($output)
        Text     = (@($output) -join "`n")
    }
}

$IntegrityTests = @(
    [PSCustomObject]@{
        File       = "01_measurement_zero_vs_missing.sql"
        Mode       = "success"
        PassCount  = 2
        ErrorCode  = $null
        Constraint = $null
    },
    [PSCustomObject]@{
        File       = "02_measurement_cycle_requires_crop.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "measurement_batches_ck_cycle_requires_crop"
    },
    [PSCustomObject]@{
        File       = "03_actuator_set_state_workflow.sql"
        Mode       = "success"
        PassCount  = 2
        ErrorCode  = $null
        Constraint = $null
    },
    [PSCustomObject]@{
        File       = "04_actuator_run_for.sql"
        Mode       = "success"
        PassCount  = 2
        ErrorCode  = $null
        Constraint = $null
    },
    [PSCustomObject]@{
        File       = "05_actuator_invalid_set_state_duration.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "actuator_commands_ck_command"
    },
    [PSCustomObject]@{
        File       = "06_actuator_invalid_run_for_target.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "actuator_commands_ck_command"
    },
    [PSCustomObject]@{
        File       = "07_nutrient_valid_application.sql"
        Mode       = "success"
        PassCount  = 2
        ErrorCode  = $null
        Constraint = $null
    },
    [PSCustomObject]@{
        File       = "08_nutrient_wrong_actuator.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1452"
        Constraint = "nutrient_applications_fk_nutrient_actuator"
    },
    [PSCustomObject]@{
        File       = "09_nutrient_invalid_amount.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "nutrient_applications_ck_amount_ml"
    },
    [PSCustomObject]@{
        File       = "10_nutrient_duplicate_uuid.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "nutrient_applications_uq_application_uuid"
    },
    [PSCustomObject]@{
        File       = "11_sync_outbox_valid_workflow.sql"
        Mode       = "success"
        PassCount  = 4
        ErrorCode  = $null
        Constraint = $null
    },
    [PSCustomObject]@{
        File       = "12_sync_outbox_invalid_json.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "sync_outbox_ck_payload_json"
    },
    [PSCustomObject]@{
        File       = "13_sync_outbox_duplicate_uuid.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "sync_outbox_uq_event_uuid"
    },
    [PSCustomObject]@{
        File       = "14_sync_outbox_synced_requires_timestamp.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "sync_outbox_ck_synced_state"
    },
    [PSCustomObject]@{
        File       = "15_crop_cycle_single_active.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "crop_cycles_uq_single_active"
    },
    [PSCustomObject]@{
        File       = "16_automation_valid_workflow.sql"
        Mode       = "success"
        PassCount  = 2
        ErrorCode  = $null
        Constraint = $null
    },
    [PSCustomObject]@{
        File       = "17_automation_invalid_action_payload.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "automation_rules_ck_action"
    },
    [PSCustomObject]@{
        File       = "18_automation_duplicate_occurrence.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "automation_executions_uq_rule_occurrence"
    },
    [PSCustomObject]@{
        File       = "19_automation_invalid_schedule_payload.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "automation_schedules_ck_type_payload"
    },
    [PSCustomObject]@{
        File       = "20_automation_invalid_weekday.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "automation_schedule_weekdays_ck_iso_weekday"
    },
    [PSCustomObject]@{
        File       = "21_automation_wrong_nutrient_actuator.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1452"
        Constraint = "automation_rules_fk_nutrient_actuator"
    },
    [PSCustomObject]@{
        File       = "22_automation_invalid_execution_state.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "automation_executions_ck_status_lifecycle"
    },
    [PSCustomObject]@{
        File       = "23_dosing_request_valid_workflow.sql"
        Mode       = "success"
        PassCount  = 3
        ErrorCode  = $null
        Constraint = $null
    },
    [PSCustomObject]@{
        File       = "24_dosing_request_requires_physical_evidence.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "dosing_requests_ck_status_lifecycle"
    },
    [PSCustomObject]@{
        File       = "25_dosing_request_rejects_wrong_command_actuator.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1452"
        Constraint = "dosing_requests_fk_actuator_command"
    }
    [PSCustomObject]@{
        File       = "26_sync_ingest_valid_workflow.sql"
        Mode       = "success"
        PassCount  = 5
        ErrorCode  = $null
        Constraint = $null
    }
    [PSCustomObject]@{
        File       = "27_sync_ingest_duplicate_batch.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "sync_ingest_batches_uq_batch_uuid"
    }
    [PSCustomObject]@{
        File       = "28_sync_ingest_duplicate_sequence.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "sync_ingest_events_uq_source_sequence"
    }
    [PSCustomObject]@{
        File       = "29_sync_ingest_invalid_json.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "sync_ingest_events_ck_event_payload_json"
    }
    [PSCustomObject]@{
        File       = "30_sync_receipt_invalid_lifecycle.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "sync_event_receipts_ck_status_lifecycle"
    }
    [PSCustomObject]@{
        File       = "31_sync_receipt_immutable.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1644"
        Constraint = "sync_event_receipts are immutable"
    }
    [PSCustomObject]@{
        File       = "32_sync_receipt_requires_event_identity.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1452"
        Constraint = "sync_event_receipts_fk_event_identity"
    }
    [PSCustomObject]@{
        File       = "33_dosing_request_external_command.sql"
        Mode       = "success"
        PassCount  = 1
        ErrorCode  = $null
        Constraint = $null
    }
    [PSCustomObject]@{
        File       = "34_alert_valid_workflow.sql"
        Mode       = "success"
        PassCount  = 7
        ErrorCode  = $null
        Constraint = $null
    }
    [PSCustomObject]@{
        File       = "35_alert_duplicate_active_dedupe.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "alerts_uq_active_dedupe"
    }
    [PSCustomObject]@{
        File       = "36_alert_invalid_lifecycle.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "alerts_ck_lifecycle"
    }
    [PSCustomObject]@{
        File       = "37_alert_duplicate_ack.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1062"
        Constraint = "alert_acknowledgements_uq_alert"
    }
    [PSCustomObject]@{
        File       = "38_alert_event_immutable.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "1644"
        Constraint = "alert_events are immutable"
    }
    [PSCustomObject]@{
        File       = "39_alert_notification_invalid_lifecycle.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "alert_notification_attempts_ck_lifecycle"
    }
    [PSCustomObject]@{
        File       = "40_smart_rule_valid.sql"
        Mode       = "success"
        PassCount  = 1
        ErrorCode  = $null
        Constraint = $null
    }
    [PSCustomObject]@{
        File       = "41_smart_rule_invalid_states.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "smart_rules_ck_states"
    }
    [PSCustomObject]@{
        File       = "42_smart_rule_rejects_dosing.sql"
        Mode       = "failure"
        PassCount  = 0
        ErrorCode  = "4025"
        Constraint = "smart_rules_ck_actuator_type"
    }
)

try {

    Write-Host ""
    Write-Host "============================================"
    Write-Host " HydroBox DB v2 - Verificación completa Core"
    Write-Host "============================================"
    Write-Host ""
    Write-Host "Imagen:     $Image"
    Write-Host "Contenedor: $TestContainer"
    Write-Host ""

    Write-Host "=== Creando MariaDB temporal ==="

    docker run -d `
        --name $TestContainer `
        -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 `
        $Image |
        Out-Null

    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible crear el contenedor temporal."
    }

    $ContainerCreated = $true

    Write-Host "OK: contenedor temporal creado."
    Write-Host ""

    Write-Host "=== Esperando MariaDB definitiva ==="

    $ready = $false

    for ($i = 1; $i -le 60; $i++) {

        $serverState = docker exec $TestContainer `
            mariadb -uroot -N -B `
            -e "SELECT @@port, @@skip_networking;" `
            2>$null

        if ($LASTEXITCODE -eq 0) {

            $parts = $serverState -split "`t"

            if (
                $parts.Count -eq 2 -and
                $parts[0] -eq "3306" -and
                $parts[1] -eq "0"
            ) {
                $ready = $true
                break
            }
        }

        Start-Sleep -Seconds 1
    }

    if (-not $ready) {
        throw "MariaDB definitiva no estuvo lista después de 60 segundos."
    }

    Write-Host "OK: MariaDB definitiva lista en puerto 3306."
    Write-Host ""

    Write-Host "=== Instalación Core desde cero ==="

    & $InstallScript `
        -ContainerName $TestContainer

    Write-Host ""
    Write-Host "OK: instalación Core completada."
    Write-Host ""

    Write-Host "=== Verificación de Fresh Install ==="

    & $FreshVerifyScript `
        -ContainerName $TestContainer

    Write-Host ""
    Write-Host "OK: fresh install validado."
    Write-Host ""

    Write-Host "=== Test permanente de esquema ==="

    $schemaResult = Invoke-ContainerSqlFile `
        -Path $SchemaTest

    if ($schemaResult.ExitCode -ne 0) {
        throw (
            "Falló el test de esquema:`n" +
            $schemaResult.Text
        )
    }

    $schemaFailures = @()

    foreach ($row in $schemaResult.Output) {

        if ([string]::IsNullOrWhiteSpace($row)) {
            continue
        }

        $parts = $row -split "`t"

        if ($parts.Count -ne 3) {
            throw "Resultado inesperado en test de esquema: $row"
        }

        $metric = $parts[0]
        $actual = [int64]$parts[1]
        $expected = [int64]$parts[2]

        if ($actual -ne $expected) {
            $schemaFailures += (
                "$metric actual=$actual expected=$expected"
            )
        }
    }

    if ($schemaFailures.Count -gt 0) {
        throw (
            "Fallaron verificaciones de esquema:`n" +
            ($schemaFailures -join "`n")
        )
    }

    Write-Host "OK: 01_fresh_install_counts.sql"
    Write-Host ""

    Write-Host "=== Tests de integridad ==="
    Write-Host ""

    foreach ($Test in $IntegrityTests) {

        $Path = Join-Path `
            $IntegrityRoot `
            $Test.File

        if (-not (Test-Path $Path)) {
            throw "No existe el test: $Path"
        }

        Write-Host ">>> $($Test.File)"

        $result = Invoke-ContainerSqlFile `
            -Path $Path

        if ($Test.Mode -eq "success") {

            if ($result.ExitCode -ne 0) {
                throw (
                    "El test debía finalizar correctamente:`n" +
                    "$($Test.File)`n" +
                    $result.Text
                )
            }

            if ($result.Text -match '(?m)^FAIL$') {
                throw (
                    "El test devolvió FAIL:`n" +
                    "$($Test.File)`n" +
                    $result.Text
                )
            }

            $passCount = (
                [regex]::Matches(
                    $result.Text,
                    '(?m)^PASS$'
                )
            ).Count

            if ($passCount -ne $Test.PassCount) {
                throw (
                    "Cantidad inesperada de PASS en " +
                    "$($Test.File). " +
                    "Actual=$passCount " +
                    "Esperado=$($Test.PassCount)"
                )
            }

            Write-Host (
                "    OK: $passCount/$($Test.PassCount) PASS"
            )
        }
        else {

            if ($result.ExitCode -eq 0) {
                throw (
                    "El test debía ser rechazado por MariaDB: " +
                    $Test.File
                )
            }

            $errorPattern = "ERROR $($Test.ErrorCode)"

            if ($result.Text -notmatch $errorPattern) {
                throw (
                    "Código de error inesperado en " +
                    "$($Test.File).`n" +
                    $result.Text
                )
            }

            if ($result.Text -notmatch [regex]::Escape(
                $Test.Constraint
            )) {
                throw (
                    "Constraint inesperada en " +
                    "$($Test.File).`n" +
                    $result.Text
                )
            }

            Write-Host (
                "    OK: rechazo esperado " +
                "ERROR $($Test.ErrorCode) / " +
                $Test.Constraint
            )
        }

        Write-Host ""
    }

    Write-Host "=== Verificación final de limpieza ==="

    & $FreshVerifyScript `
        -ContainerName $TestContainer

    Write-Host ""
    Write-Host "OK: la base quedó limpia tras todos los tests."
    Write-Host ""

    Write-Host "=== Verificación de upgrade v2 -> v3 ==="

    & $UpgradeVerifyScript -Image $Image

    Write-Host ""
    Write-Host "OK: upgrade v2 -> v3 validado."
    Write-Host ""

    Write-Host "=== Verificación de upgrade v3 -> v4 ==="

    & $UpgradeV4VerifyScript -Image $Image

    Write-Host ""
    Write-Host "OK: upgrade v3 -> v4 validado."
    Write-Host ""

    Write-Host "=== Verificación de upgrade v4 -> v5 ==="

    & $UpgradeV5VerifyScript -Image $Image

    Write-Host ""
    Write-Host "OK: upgrade v4 -> v5 validado."
    Write-Host ""

    Write-Host "=== Verificación de upgrade v5 -> v6 ==="

    & $UpgradeV6VerifyScript -Image $Image

    Write-Host ""
    Write-Host "OK: upgrade v5 -> v6 validado."
    Write-Host ""

    Write-Host "=== Verificación de upgrade v6 -> v7 ==="

    & $UpgradeV7VerifyScript -Image $Image

    Write-Host ""
    Write-Host "OK: upgrade v6 -> v7 validado."
    Write-Host ""

    & (Join-Path $RepoRoot 'database/scripts/verify/verify-local-command-registration.ps1') -Image $Image
    & (Join-Path $RepoRoot 'database/scripts/verify/verify-control-authority.ps1') -Image $Image

    $Succeeded = $true

    Write-Host "============================================"
    Write-Host " HydroBox DB v2 - CORE VALIDADO"
    Write-Host "============================================"
    Write-Host ""
    Write-Host "Fresh install:   OK"
    Write-Host "Schema tests:    OK"
    Write-Host "Integrity tests: 42/42 OK"
    Write-Host "Final cleanup:   OK"
    Write-Host "Upgrade v2->v3:  OK"
    Write-Host "Upgrade v3->v4:  OK"
    Write-Host "Upgrade v4->v5:  OK"
    Write-Host "Upgrade v5->v6:  OK"
    Write-Host "Upgrade v6->v7:  OK"
    Write-Host "Local receipts fresh/v7->v8: OK"
    Write-Host "Authority fresh/v8->v9: OK"
    Write-Host ""
}
finally {

    if ($ContainerCreated) {

        if (
            -not $Succeeded -and
            $KeepContainerOnFailure
        ) {
            Write-Host ""
            Write-Host (
                "El contenedor de diagnóstico se conserva:"
            )
            Write-Host $TestContainer
        }
        else {
            Write-Host ""
            Write-Host "Eliminando contenedor temporal..."

            docker rm -f $TestContainer `
                2>$null |
                Out-Null

            Write-Host "OK: contenedor temporal eliminado."
        }
    }
}
