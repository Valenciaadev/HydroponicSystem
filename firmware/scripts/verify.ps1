param(
    [string]$Compiler = 'g++'
)

$ErrorActionPreference = 'Stop'
$firmwareRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $firmwareRoot '..')).Path
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
$buildRoot = Join-Path $firmwareRoot 'build'
$protocolTests = Join-Path $buildRoot 'firmware_protocol_tests.exe'
$runtimeTests = Join-Path $buildRoot 'firmware_runtime_tests.exe'
$applicationTests = Join-Path $buildRoot 'firmware_application_tests.exe'
$runtimeTrace = Join-Path $buildRoot 'firmware_runtime_trace.exe'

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
    (Join-Path $firmwareRoot 'src\application.cpp') `
    (Join-Path $firmwareRoot 'src\protocol.cpp') `
    (Join-Path $firmwareRoot 'src\runtime.cpp') `
    (Join-Path $firmwareRoot 'tests\protocol_tests.cpp') `
    -o $protocolTests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $protocolTests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $compilerCommand.Source `
    -std=c++17 -Wall -Wextra -Wpedantic -Werror `
    -I (Join-Path $firmwareRoot 'include') `
    (Join-Path $firmwareRoot 'src\application.cpp') `
    (Join-Path $firmwareRoot 'src\protocol.cpp') `
    (Join-Path $firmwareRoot 'src\runtime.cpp') `
    (Join-Path $firmwareRoot 'tests\runtime_tests.cpp') `
    -o $runtimeTests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $runtimeTests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $compilerCommand.Source `
    -std=c++17 -Wall -Wextra -Wpedantic -Werror `
    -I (Join-Path $firmwareRoot 'include') `
    (Join-Path $firmwareRoot 'src\application.cpp') `
    (Join-Path $firmwareRoot 'src\protocol.cpp') `
    (Join-Path $firmwareRoot 'src\runtime.cpp') `
    (Join-Path $firmwareRoot 'tests\application_tests.cpp') `
    -o $applicationTests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $applicationTests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $compilerCommand.Source `
    -std=c++17 -Wall -Wextra -Wpedantic -Werror `
    -I (Join-Path $firmwareRoot 'include') `
    (Join-Path $firmwareRoot 'src\application.cpp') `
    (Join-Path $firmwareRoot 'src\protocol.cpp') `
    (Join-Path $firmwareRoot 'src\runtime.cpp') `
    (Join-Path $firmwareRoot 'tests\runtime_trace.cpp') `
    -o $runtimeTrace
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $runtimeTrace | Set-Content -Encoding ascii (Join-Path $buildRoot 'runtime_trace.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python (Join-Path $firmwareRoot 'tests\validate_runtime_trace.py') (Join-Path $buildRoot 'runtime_trace.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$nanoPeer = Join-Path $buildRoot 'firmware_nano_peer.exe'
$nanoBoot = Join-Path $buildRoot 'firmware_nano_boot_tests.exe'
& $compilerCommand.Source -std=c++17 -Wall -Wextra -Wpedantic -Werror `
    (Join-Path $firmwareRoot 'tests\nano_runtime_peer.cpp') -o $nanoPeer
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $compilerCommand.Source -std=c++17 -Wall -Wextra -Wpedantic -Werror `
    (Join-Path $firmwareRoot 'tests\nano_boot_tests.cpp') -o $nanoBoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $nanoBoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$nanoDisabled = Join-Path $buildRoot 'firmware_nano_disabled_tests.exe'
& $compilerCommand.Source -std=c++17 -Wall -Wextra -Wpedantic -Werror `
    -I (Join-Path $firmwareRoot 'tests\arduino_fakes') -D__AVR_ATmega328P__ `
    (Join-Path $firmwareRoot 'tests\nano_sketch_disabled_tests.cpp') -o $nanoDisabled
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $nanoDisabled
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$previousNanoPeer = $env:HYDROBOX_NANO_PEER
try {
    $env:HYDROBOX_NANO_PEER = $nanoPeer
    & $python (Join-Path $firmwareRoot 'tests\test_nano_runtime.py') -v
    $nanoExit = $LASTEXITCODE
} finally { $env:HYDROBOX_NANO_PEER = $previousNanoPeer }
if ($nanoExit -ne 0) { exit $nanoExit }
