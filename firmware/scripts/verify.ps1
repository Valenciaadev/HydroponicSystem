param(
    [string]$Compiler = 'g++'
)

$ErrorActionPreference = 'Stop'
$firmwareRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $firmwareRoot '..')).Path
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
$buildRoot = Join-Path $firmwareRoot 'build'
$testBinary = Join-Path $buildRoot 'firmware_protocol_tests.exe'

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Desktop CPython environment was not found.'
}

& $python (Join-Path $firmwareRoot 'tests\generate_fixture_header.py') --check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$compilerCommand = Get-Command $Compiler -ErrorAction SilentlyContinue
if (-not $compilerCommand) {
    throw "C++ compiler '$Compiler' was not found. Use the documented isolated Docker verification."
}

New-Item -ItemType Directory -Force -Path $buildRoot | Out-Null
& $compilerCommand.Source `
    -std=c++17 -Wall -Wextra -Wpedantic -Werror `
    -I (Join-Path $firmwareRoot 'include') `
    (Join-Path $firmwareRoot 'src\protocol.cpp') `
    (Join-Path $firmwareRoot 'tests\protocol_tests.cpp') `
    -o $testBinary
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $testBinary
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
