param(
    [string]$PythonPath,
    [string]$DockerPath = 'docker',
    [string]$FirmwareImage = 'gcc:14.2.0-bookworm',
    [string]$MariaDbImage = 'mariadb:10.6.23',
    [ValidateRange(30, 3600)]
    [int]$StepTimeoutSeconds = 900
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not $PythonPath) {
    $PythonPath = @(
        (Join-Path $repoRoot '.venv\Scripts\python.exe'),
        (Join-Path $repoRoot '.venv/bin/python')
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
}
if (-not $PythonPath -or -not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
    throw 'PythonPath does not identify the HydroBox Python executable.'
}
$PythonPath = (Resolve-Path -LiteralPath $PythonPath).Path

$docker = Get-Command $DockerPath -ErrorAction SilentlyContinue
if (-not $docker) {
    throw "Docker executable '$DockerPath' was not found."
}
$DockerPath = $docker.Source
$powerShellPath = (Get-Process -Id $PID).Path
$runId = [guid]::NewGuid().ToString('N')
$oldRunId = $env:HYDROBOX_SIMULATION_RUN_ID
$oldPath = $env:PATH
$completedSteps = 0

function Invoke-BoundedProcess {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [Parameter(Mandatory = $true)]
        [string]$FilePath,
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments,
        [int]$TimeoutSeconds = $StepTimeoutSeconds
    )

    Write-Host "`n=== $Name ==="
    $startInfo = [System.Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $FilePath
    $startInfo.WorkingDirectory = $repoRoot
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    foreach ($argument in $Arguments) {
        $startInfo.ArgumentList.Add([string]$argument)
    }

    $process = [System.Diagnostics.Process]::new()
    $process.StartInfo = $startInfo
    if (-not $process.Start()) {
        throw "$Name could not be started."
    }
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
        try {
            $process.Kill($true)
            $process.WaitForExit()
        }
        catch {
            Write-Warning "$Name process tree could not be drained cleanly: $_"
        }
        throw "$Name exceeded its $TimeoutSeconds second timeout."
    }

    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $stderr = $stderrTask.GetAwaiter().GetResult()
    if ($stdout) {
        [Console]::Out.Write($stdout)
    }
    if ($stderr) {
        [Console]::Error.Write($stderr)
    }
    if ($process.ExitCode -ne 0) {
        throw "$Name failed with exit code $($process.ExitCode)."
    }
    $script:completedSteps += 1
}

function Remove-RunContainers {
    try {
        [string[]]$containerIds = @(
            @(
                & $DockerPath ps -aq --filter "label=hydrobox.test_run=$runId" 2>$null
            ) | Where-Object { $_ }
        )
        if ($LASTEXITCODE -eq 0 -and $containerIds.Count -gt 0) {
            & $DockerPath rm -f @containerIds 2>$null | Out-Null
            Write-Host "Cleanup: removed $($containerIds.Count) temporary container(s)."
        }
    }
    catch {
        Write-Warning "Could not verify temporary container cleanup: $_"
    }
}

try {
    $env:HYDROBOX_SIMULATION_RUN_ID = $runId
    $env:PATH = "$(Split-Path -Parent $DockerPath);$oldPath"

    Invoke-BoundedProcess `
        -Name 'Preflight: firmware image is local' `
        -FilePath $DockerPath `
        -Arguments @('image', 'inspect', '--format', '{{.Id}}', $FirmwareImage) `
        -TimeoutSeconds 30
    Invoke-BoundedProcess `
        -Name 'Preflight: MariaDB image is local' `
        -FilePath $DockerPath `
        -Arguments @('image', 'inspect', '--format', '{{.Id}}', $MariaDbImage) `
        -TimeoutSeconds 30
    Invoke-BoundedProcess `
        -Name 'Protocol v1 reference and deterministic simulator' `
        -FilePath $PythonPath `
        -Arguments @(
            '-m', 'unittest', '-v',
            'protocol.tests.test_protocol_v1',
            'protocol.tests.test_protocol_v1_simulator'
        )
    Invoke-BoundedProcess `
        -Name 'Edge package, contracts, failures and integration' `
        -FilePath $powerShellPath `
        -Arguments @(
            '-NoLogo', '-NoProfile', '-File',
            (Join-Path $repoRoot 'edge\scripts\verify.ps1'),
            '-PythonPath', $PythonPath
        )
    Invoke-BoundedProcess `
        -Name 'Firmware host runtime and reference trace' `
        -FilePath $powerShellPath `
        -Arguments @(
            '-NoLogo', '-NoProfile', '-File',
            (Join-Path $repoRoot 'firmware\scripts\verify-docker.ps1'),
            '-PythonPath', $PythonPath,
            '-DockerPath', $DockerPath,
            '-Image', $FirmwareImage
        )
    Invoke-BoundedProcess `
        -Name 'Edge to real C++ firmware host peer' `
        -FilePath $powerShellPath `
        -Arguments @(
            '-NoLogo', '-NoProfile', '-File',
            (Join-Path $repoRoot 'edge\scripts\verify-firmware-integration.ps1'),
            '-DockerPath', $DockerPath,
            '-Image', $FirmwareImage
        )
    Invoke-BoundedProcess `
        -Name 'Desktop, Edge ingress and Core on temporary MariaDB' `
        -FilePath $powerShellPath `
        -Arguments @(
            '-NoLogo', '-NoProfile', '-File',
            (Join-Path $repoRoot 'database\scripts\verify\verify-automation-repository.ps1'),
            '-PythonPath', $PythonPath,
            '-Image', $MariaDbImage
        )

    Write-Host "`nPASS: HydroBox contract simulation completed $completedSteps bounded steps."
}
finally {
    Remove-RunContainers
    $env:PATH = $oldPath
    if ($null -eq $oldRunId) {
        Remove-Item Env:HYDROBOX_SIMULATION_RUN_ID -ErrorAction SilentlyContinue
    }
    else {
        $env:HYDROBOX_SIMULATION_RUN_ID = $oldRunId
    }
}
