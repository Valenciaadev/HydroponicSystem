param(
    [string]$Image = "mariadb:10.6.23",
    [string]$PythonPath,
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (
    Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
).Path
$InstallScript = Join-Path `
    $RepoRoot `
    "database\scripts\install\install-core.ps1"
$Python = if ($PythonPath) {
    $PythonPath
}
else {
    @(
        (Join-Path $RepoRoot ".venv\Scripts\python.exe"),
        (Join-Path $RepoRoot ".venv/bin/python")
    ) | Where-Object { Test-Path $_ } | Select-Object -First 1
}

foreach ($RequiredPath in @($InstallScript, $Python)) {
    if (-not $RequiredPath -or -not (Test-Path $RequiredPath)) {
        throw "No existe el recurso requerido: $RequiredPath"
    }
}

$TestContainer = (
    "hydrobox-automation-repository-test-" +
    (Get-Date -Format "yyyyMMddHHmmss") +
    "-" +
    ([guid]::NewGuid().ToString("N").Substring(0, 6))
)
$TestPassword = [guid]::NewGuid().ToString("N")
$ContainerCreated = $false
$Succeeded = $false
$DatabaseEnvironmentNames = @(
    "HYDROBOX_DB_HOST",
    "HYDROBOX_DB_PORT",
    "HYDROBOX_DB_USER",
    "HYDROBOX_DB_PASSWORD"
)
$OriginalDatabaseEnvironment = @{}

foreach ($Name in $DatabaseEnvironmentNames) {
    $EnvironmentItem = Get-Item `
        -Path "Env:$Name" `
        -ErrorAction SilentlyContinue
    $OriginalDatabaseEnvironment[$Name] = if ($null -eq $EnvironmentItem) {
        $null
    }
    else {
        $EnvironmentItem.Value
    }
}

try {
    Write-Host "Creando MariaDB temporal para AutomationRepository..."

    $DockerRunArguments = @(
        "run",
        "-d",
        "--pull",
        "never",
        "--name",
        $TestContainer
    )
    if ($env:HYDROBOX_SIMULATION_RUN_ID) {
        $DockerRunArguments += @(
            "--label",
            "hydrobox.test_run=$($env:HYDROBOX_SIMULATION_RUN_ID)"
        )
    }
    $DockerRunArguments += @(
        "-e",
        "MARIADB_ROOT_PASSWORD=$TestPassword",
        "-p",
        "127.0.0.1::3306",
        $Image
    )

    docker @DockerRunArguments | Out-Null

    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible crear el contenedor temporal."
    }

    $ContainerCreated = $true
    $ready = $false

    for ($i = 1; $i -le 60; $i++) {
        $serverState = docker exec $TestContainer `
            mariadb -uroot "-p$TestPassword" -N -B `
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
        throw "MariaDB no estuvo lista después de 60 segundos."
    }

    & $InstallScript -ContainerName $TestContainer

    $PortOutput = docker port $TestContainer "3306/tcp"

    if ($LASTEXITCODE -ne 0 -or -not $PortOutput) {
        throw "No fue posible resolver el puerto temporal de MariaDB."
    }

    $TestPort = ($PortOutput.Trim() -split ':')[-1]

    $env:HYDROBOX_DB_HOST = "127.0.0.1"
    $env:HYDROBOX_DB_PORT = $TestPort
    $env:HYDROBOX_DB_USER = "root"
    $env:HYDROBOX_DB_PASSWORD = $TestPassword

    # Preserve discovery and its existing outer timeout. If native Qt blocks,
    # emit Python thread stacks without locals; do not hide/skip tests or retry.
    $TestRunner = @'
import faulthandler
import unittest

faulthandler.enable()
faulthandler.dump_traceback_later(120, repeat=True)
try:
    unittest.main(module=None, argv=['unittest', 'discover', '-v', '-s', 'tests', '-p', 'test_*.py'])
finally:
    faulthandler.cancel_dump_traceback_later()
'@
    & $Python -X faulthandler -c $TestRunner

    if ($LASTEXITCODE -ne 0) {
        throw "Fallaron los tests de Automation."
    }

    $Succeeded = $true
    Write-Host "Automation Repository/Service: tests OK."
}
finally {
    if ($ContainerCreated) {
        if (-not $Succeeded -and $KeepContainerOnFailure) {
            Write-Host "Contenedor de diagnóstico conservado:"
            Write-Host $TestContainer
        }
        else {
            docker rm -f $TestContainer 2>$null | Out-Null
            Write-Host "OK: contenedor temporal eliminado."
        }
    }

    foreach ($Name in $DatabaseEnvironmentNames) {
        $OldValue = $OriginalDatabaseEnvironment[$Name]
        if ($null -eq $OldValue) {
            Remove-Item -Path "Env:$Name" -ErrorAction SilentlyContinue
        }
        else {
            Set-Item -Path "Env:$Name" -Value $OldValue
        }
    }
}
