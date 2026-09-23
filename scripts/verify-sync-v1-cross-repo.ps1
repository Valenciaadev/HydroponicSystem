[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$PhpPath = 'php',
    [string]$WebRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not $WebRoot) {
    $WebRoot = Join-Path $repoRoot '..\Web'
}
$webRoot = (Resolve-Path -LiteralPath $WebRoot).Path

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

if (-not $PythonPath) {
    $PythonPath = @(
        (Join-Path $repoRoot 'edge\.venv\Scripts\python.exe'),
        (Join-Path $repoRoot 'edge\.venv/bin/python')
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
}
if (-not $PythonPath) {
    throw 'PythonPath debe identificar un runtime Edge CPython 3.10.'
}

$python = Resolve-Executable -Candidate $PythonPath
$php = Resolve-Executable -Candidate $PhpPath
$runner = Join-Path $repoRoot 'edge\scripts\run-sync-v1-cross-repo-tests.py'
$bridge = Join-Path $webRoot 'scripts\sync-v1-test-bridge.php'
$support = Join-Path $webRoot 'tests\Support\SyncV1TestDatabase.php'
foreach ($required in @($runner, $bridge, $support, (Join-Path $webRoot 'vendor\autoload.php'))) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Falta un prerequisito del harness: $required"
    }
}

$version = & $python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
if ($LASTEXITCODE -ne 0 -or $version -ne '3.10') {
    throw "El harness requiere CPython 3.10; se recibió '$version'."
}
& $php -l $bridge
if ($LASTEXITCODE -ne 0) {
    throw 'El bridge PHP Sync v1 tiene sintaxis inválida.'
}
& $php -l $support
if ($LASTEXITCODE -ne 0) {
    throw 'El soporte de DB temporal Sync v1 tiene sintaxis inválida.'
}

$previous = @{
    WebRoot = $env:HYDROBOX_SYNC_TEST_WEB_ROOT
    Php = $env:HYDROBOX_SYNC_TEST_PHP
}
try {
    $env:HYDROBOX_SYNC_TEST_WEB_ROOT = $webRoot
    $env:HYDROBOX_SYNC_TEST_PHP = $php
    & $python $runner
    if ($LASTEXITCODE -ne 0) {
        throw "El harness Sync v1 falló con exit code $LASTEXITCODE."
    }
    Write-Host 'PASS: Edge HTTPS adapter <-> Laravel API v1 <-> SQLite temporal.'
}
finally {
    if ($null -eq $previous.WebRoot) { Remove-Item Env:HYDROBOX_SYNC_TEST_WEB_ROOT -ErrorAction SilentlyContinue } else { $env:HYDROBOX_SYNC_TEST_WEB_ROOT = $previous.WebRoot }
    if ($null -eq $previous.Php) { Remove-Item Env:HYDROBOX_SYNC_TEST_PHP -ErrorAction SilentlyContinue } else { $env:HYDROBOX_SYNC_TEST_PHP = $previous.Php }
}
