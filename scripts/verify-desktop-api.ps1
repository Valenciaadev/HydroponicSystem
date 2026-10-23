[CmdletBinding()]
param([string]$PythonPath, [string]$PhpPath = 'php', [string]$WebRoot)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$desktop = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not $PythonPath) { $PythonPath = Join-Path $desktop '.venv/Scripts/python.exe' }
if (-not $WebRoot) { $WebRoot = Join-Path $desktop '../Web' }
$python = (Resolve-Path -LiteralPath $PythonPath).Path
$web = (Resolve-Path -LiteralPath $WebRoot).Path
# Resolve Herd's Windows shim to PHP_BINARY; Popen needs an executable, not a BAT.
$php = & $PhpPath -r 'echo PHP_BINARY;'
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $php -PathType Leaf)) {
    throw 'An installed PHP executable with Web lock dependencies is required.'
}
$temporary = Join-Path $desktop '../.artifacts/api-web-integration'
New-Item -ItemType Directory -Path $temporary -Force | Out-Null
$values = @{
    HYDROBOX_API_WEB_INTEGRATION = '1'; HYDROBOX_TEST_WEB_ROOT = $web; HYDROBOX_TEST_PHP = $php
    HYDROBOX_ENV_FILE = (Join-Path $temporary 'nonexistent-test.env')
    QT_QPA_PLATFORM = 'offscreen'; TEMP = $temporary; TMP = $temporary
}
if (Test-Path -LiteralPath $values.HYDROBOX_ENV_FILE) {
    throw 'The isolated environment marker must not identify an existing file.'
}
$previous = @{}
Push-Location -LiteralPath $desktop
try {
    foreach ($name in $values.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $values[$name], 'Process')
    }
    & $python -X faulthandler -m unittest -v tests.test_api_web_integration
    if ($LASTEXITCODE -ne 0) { throw 'Desktop/Laravel/Core disposable acceptance failed.' }
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
    Pop-Location
}
