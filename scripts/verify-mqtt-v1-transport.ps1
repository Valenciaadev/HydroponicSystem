[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$PhpPath = 'php',
    [string]$OpenSslPath = 'openssl',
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
    throw 'PythonPath debe identificar un runtime Edge CPython 3.10 con paho-mqtt instalado.'
}

$python = Resolve-Executable -Candidate $PythonPath
$php = Resolve-Executable -Candidate $PhpPath
$openssl = Resolve-Executable -Candidate $OpenSslPath
$runner = Join-Path $repoRoot 'edge\scripts\run-mqtt-transport-tests.py'
$phpRunner = Join-Path $webRoot 'scripts\mqtt-v1-publish-fixture.php'
$fixtures = Join-Path $webRoot 'docs\mqtt\v1\golden_messages.json'
foreach ($required in @($runner, $phpRunner, $fixtures, (Join-Path $webRoot 'vendor\autoload.php'))) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Falta un prerequisito del harness: $required"
    }
}

$version = & $python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
if ($LASTEXITCODE -ne 0 -or $version -ne '3.10') {
    throw "El harness requiere CPython 3.10; se recibió '$version'."
}
& $python -c 'import paho.mqtt; print(paho.mqtt.__version__)'
if ($LASTEXITCODE -ne 0) {
    throw 'El runtime Edge no contiene paho-mqtt.'
}
& $php -l $phpRunner
if ($LASTEXITCODE -ne 0) {
    throw 'El runner PHP MQTT tiene sintaxis inválida.'
}
& $openssl version
if ($LASTEXITCODE -ne 0) {
    throw 'OpenSSL no está disponible para crear la PKI temporal.'
}

$previous = @{
    WebRoot = $env:HYDROBOX_MQTT_TEST_WEB_ROOT
    Php = $env:HYDROBOX_MQTT_TEST_PHP
    OpenSsl = $env:HYDROBOX_MQTT_TEST_OPENSSL
}
try {
    $env:HYDROBOX_MQTT_TEST_WEB_ROOT = $webRoot
    $env:HYDROBOX_MQTT_TEST_PHP = $php
    $env:HYDROBOX_MQTT_TEST_OPENSSL = $openssl
    & $python $runner
    if ($LASTEXITCODE -ne 0) {
        throw "El harness MQTT v1 falló con exit code $LASTEXITCODE."
    }
    Write-Host 'PASS: Web -> broker MQTT 3.1.1 mTLS/ACL -> Edge -> SQLite.'
}
finally {
    if ($null -eq $previous.WebRoot) { Remove-Item Env:HYDROBOX_MQTT_TEST_WEB_ROOT -ErrorAction SilentlyContinue } else { $env:HYDROBOX_MQTT_TEST_WEB_ROOT = $previous.WebRoot }
    if ($null -eq $previous.Php) { Remove-Item Env:HYDROBOX_MQTT_TEST_PHP -ErrorAction SilentlyContinue } else { $env:HYDROBOX_MQTT_TEST_PHP = $previous.Php }
    if ($null -eq $previous.OpenSsl) { Remove-Item Env:HYDROBOX_MQTT_TEST_OPENSSL -ErrorAction SilentlyContinue } else { $env:HYDROBOX_MQTT_TEST_OPENSSL = $previous.OpenSsl }
}
