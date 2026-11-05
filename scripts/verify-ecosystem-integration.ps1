[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$PhpPath = 'php',
    [string]$DockerPath = 'docker',
    [string]$OpenSslPath = 'openssl',
    [string]$WebRoot,
    [string]$MobileRoot,
    [string]$EvidencePath,
    [ValidateRange(30, 3600)]
    [int]$StepTimeoutSeconds = 1200,
    [switch]$ContractsOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib/process-output.ps1')

$desktopRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not $WebRoot) { $WebRoot = Join-Path $desktopRoot '..\Web' }
if (-not $MobileRoot) { $MobileRoot = Join-Path $desktopRoot '..\Mobile' }
$web = (Resolve-Path -LiteralPath $WebRoot).Path
$mobile = (Resolve-Path -LiteralPath $MobileRoot).Path
$powerShell = (Get-Process -Id $PID).Path
$results = [System.Collections.Generic.List[object]]::new()
$startedAt = [DateTimeOffset]::UtcNow

function Resolve-Executable {
    param([Parameter(Mandatory = $true)][string]$Candidate)

    if (Test-Path -LiteralPath $Candidate -PathType Leaf) {
        return (Resolve-Path -LiteralPath $Candidate).Path
    }
    $command = Get-Command -Name $Candidate -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        throw "No se encontró '$Candidate'. Indica su ruta mediante el parámetro correspondiente."
    }
    return $command.Source
}

function Get-RepositoryHead {
    param([Parameter(Mandatory = $true)][string]$Root)

    $head = & git -c "safe.directory=$Root" -C $Root rev-parse HEAD
    if ($LASTEXITCODE -ne 0 -or -not $head) {
        throw "No se pudo resolver HEAD en $Root."
    }
    return ($head | Select-Object -First 1).Trim()
}

function Write-Evidence {
    param([string]$Outcome)

    if (-not $EvidencePath) { return }
    $target = [System.IO.Path]::GetFullPath($EvidencePath)
    $parent = Split-Path -Parent $target
    if ($parent) { [System.IO.Directory]::CreateDirectory($parent) | Out-Null }
    $document = [ordered]@{
        schema = 'hydrobox.ecosystem-integration-evidence.v1'
        outcome = $Outcome
        started_at = $startedAt.ToString('o')
        finished_at = [DateTimeOffset]::UtcNow.ToString('o')
        repositories = [ordered]@{
            desktop = Get-RepositoryHead -Root $desktopRoot
            web = Get-RepositoryHead -Root $web
            mobile = Get-RepositoryHead -Root $mobile
        }
        steps = @($results)
    }
    [System.IO.File]::WriteAllText(
        $target,
        ($document | ConvertTo-Json -Depth 6) + [Environment]::NewLine,
        [System.Text.UTF8Encoding]::new($false)
    )
    Write-Host "Evidence: $target"
}

function Invoke-BoundedProcess {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [int]$TimeoutSeconds = $StepTimeoutSeconds
    )

    Write-Host "`n=== $Name ==="
    $stepStarted = [DateTimeOffset]::UtcNow
    $startInfo = [System.Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $FilePath
    $startInfo.WorkingDirectory = $WorkingDirectory
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    foreach ($argument in $Arguments) { $startInfo.ArgumentList.Add([string]$argument) }

    $process = [System.Diagnostics.Process]::new()
    $process.StartInfo = $startInfo
    try {
        if (-not $process.Start()) { throw "$Name could not be started." }
        if (-not (Wait-ProcessWithOutput -Process $process -TimeoutSeconds $TimeoutSeconds)) {
            throw "$Name exceeded its $TimeoutSeconds second timeout."
        }
        if ($process.ExitCode -ne 0) {
            throw "$Name failed with exit code $($process.ExitCode)."
        }
        $results.Add([ordered]@{
            name = $Name
            outcome = 'passed'
            duration_seconds = [Math]::Round(([DateTimeOffset]::UtcNow - $stepStarted).TotalSeconds, 3)
        })
    }
    catch {
        $results.Add([ordered]@{
            name = $Name
            outcome = 'failed'
            duration_seconds = [Math]::Round(([DateTimeOffset]::UtcNow - $stepStarted).TotalSeconds, 3)
            error = $_.Exception.Message
        })
        throw
    }
    finally {
        $process.Dispose()
    }
}

$outcome = 'failed'
try {
    if (-not $PythonPath) {
        $PythonPath = @(
            (Join-Path $desktopRoot 'edge\.venv\Scripts\python.exe'),
            (Join-Path $desktopRoot 'edge\.venv/bin/python'),
            (Join-Path $desktopRoot '.venv\Scripts\python.exe'),
            (Join-Path $desktopRoot '.venv/bin/python')
        ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    }
    if (-not $PythonPath) { throw 'PythonPath debe identificar un runtime CPython 3.10 de HydroBox.' }
    $python = Resolve-Executable -Candidate $PythonPath

    $contractVerifier = Join-Path $PSScriptRoot 'verify_ecosystem_contracts.py'
    $required = @(
        $contractVerifier,
        (Join-Path $PSScriptRoot 'verify-sync-v1-cross-repo.ps1'),
        (Join-Path $PSScriptRoot 'verify-mqtt-v1-transport.ps1'),
        (Join-Path $PSScriptRoot 'verify-contract-simulation.ps1'),
        (Join-Path $web 'docs\api\mobile_v1_operations.json'),
        (Join-Path $mobile 'docs\api\v1\mobile_v1_operations.json')
    )
    foreach ($path in $required) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Falta un prerequisito del ecosistema: $path"
        }
    }

    Invoke-BoundedProcess `
        -Name 'Canonical cross-repository contract mirrors' `
        -FilePath $python `
        -Arguments @(
            $contractVerifier,
            '--desktop-root', $desktopRoot,
            '--web-root', $web,
            '--mobile-root', $mobile
        ) `
        -WorkingDirectory $desktopRoot `
        -TimeoutSeconds 60

    if (-not $ContractsOnly) {
        $php = Resolve-Executable -Candidate $PhpPath
        $docker = Resolve-Executable -Candidate $DockerPath
        $openssl = Resolve-Executable -Candidate $OpenSslPath
        foreach ($path in @(
            (Join-Path $web 'vendor\autoload.php'),
            (Join-Path $mobile 'scripts\verify-mobile-baseline.ps1')
        )) {
            if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
                throw "Falta un prerequisito del harness completo: $path"
            }
        }

        Invoke-BoundedProcess `
            -Name 'Edge HTTPS adapter to Laravel and temporary SQLite' `
            -FilePath $powerShell `
            -Arguments @(
                '-NoLogo', '-NoProfile', '-File',
                (Join-Path $PSScriptRoot 'verify-sync-v1-cross-repo.ps1'),
                '-PythonPath', $python,
                '-PhpPath', $php,
                '-WebRoot', $web
            ) `
            -WorkingDirectory $desktopRoot

        Invoke-BoundedProcess `
            -Name 'Web publisher through ephemeral MQTT mTLS broker to Edge SQLite' `
            -FilePath $powerShell `
            -Arguments @(
                '-NoLogo', '-NoProfile', '-File',
                (Join-Path $PSScriptRoot 'verify-mqtt-v1-transport.ps1'),
                '-PythonPath', $python,
                '-PhpPath', $php,
                '-OpenSslPath', $openssl,
                '-WebRoot', $web
            ) `
            -WorkingDirectory $desktopRoot

        Invoke-BoundedProcess `
            -Name 'Desktop, Edge, Firmware peer and temporary Core DB simulation' `
            -FilePath $powerShell `
            -Arguments @(
                '-NoLogo', '-NoProfile', '-File',
                (Join-Path $PSScriptRoot 'verify-contract-simulation.ps1'),
                '-PythonPath', $python,
                '-DockerPath', $docker,
                '-StepTimeoutSeconds', "$StepTimeoutSeconds"
            ) `
            -WorkingDirectory $desktopRoot

        Invoke-BoundedProcess `
            -Name 'Local command provenance fresh and upgrade without dispatch' `
            -FilePath $powerShell `
            -Arguments @(
                '-NoLogo', '-NoProfile', '-File',
                (Join-Path $desktopRoot 'database/scripts/verify/verify-local-command-registration.ps1')
            ) `
            -WorkingDirectory $desktopRoot

        Invoke-BoundedProcess `
            -Name 'Local provenance and authority transactions on canonical temporary Core' `
            -FilePath $powerShell `
            -Arguments @(
                '-NoLogo', '-NoProfile', '-File',
                (Join-Path $web 'scripts/verify-local-command-registration.ps1'),
                '-PhpPath', $php, '-TestFile', 'All'
            ) `
            -WorkingDirectory $web

        Invoke-BoundedProcess `
            -Name 'Control authority storage fresh and v8 upgrade without activation' `
            -FilePath $powerShell `
            -Arguments @(
                '-NoLogo', '-NoProfile', '-File',
                (Join-Path $desktopRoot 'database/scripts/verify/verify-control-authority.ps1')
            ) `
            -WorkingDirectory $desktopRoot

        $webTests = @(
            'vendor/bin/pest',
            'tests/Unit/LocalCommandRegistrationContractTest.php',
            'tests/Unit/AutomationRegistrationContractTest.php',
            'tests/Unit/TimedAutomationRegistrationContractTest.php',
            'tests/Unit/ControlAuthorityContractTest.php',
            'tests/Unit/SyncV1ContractTest.php',
            'tests/Unit/SyncV2ContractTest.php',
            'tests/Unit/AutomationOmissionContractTest.php',
            'tests/Feature/Api/V1/AutomationOmissionApiTest.php',
            'tests/Feature/Api/V1/CommandRejectionTest.php',
            'tests/Feature/Api/V1/LocalCommandRegistrationApiTest.php',
            'tests/Feature/Api/V1/AutomationRegistrationApiTest.php',
            'tests/Feature/Api/V1/ControlAuthorityApiTest.php',
            'tests/Feature/Api/V1/ControlAuthorityCommandTest.php',
            'tests/Feature/Api/V1/AuthTokenApiTest.php',
            'tests/Feature/Api/V1/CatalogApiTest.php',
            'tests/Feature/Api/V1/CycleApiTest.php',
            'tests/Feature/Api/V1/TelemetryApiTest.php',
            'tests/Feature/Api/V1/ControlApiTest.php',
            'tests/Feature/Api/V1/SyncApiTest.php',
            'tests/Feature/MqttV1/MqttOutboxWorkerTest.php',
            'tests/Feature/Api/V1/AutomationApiTest.php',
            'tests/Feature/Api/V1/MobileApiConsumerContractTest.php',
            'tests/Unit/OpenApiV1DesignTest.php',
            'tests/Unit/OpenApiV1ExamplesTest.php'
        )
        Invoke-BoundedProcess `
            -Name 'Web API v1 consumer and domain contracts' `
            -FilePath $php `
            -Arguments $webTests `
            -WorkingDirectory $web

        Invoke-BoundedProcess `
            -Name 'Mobile API client, offline cache, lint and debug assembly' `
            -FilePath $powerShell `
            -Arguments @(
                '-NoLogo', '-NoProfile', '-File',
                (Join-Path $mobile 'scripts\verify-mobile-baseline.ps1')
            ) `
            -WorkingDirectory $mobile
    }

    $outcome = 'passed'
    Write-Host "`nPASS: HydroBox ecosystem integration completed $($results.Count) bounded steps."
}
finally {
    Write-Evidence -Outcome $outcome
}
