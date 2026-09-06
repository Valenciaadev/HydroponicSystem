param(
    [string]$DockerPath = 'docker',
    [string]$Image = 'gcc:14.2.0-bookworm'
)

$ErrorActionPreference = 'Stop'
$firmwareRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $firmwareRoot '..')).Path
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Desktop CPython environment was not found.'
}

& $python (Join-Path $firmwareRoot 'tests\generate_fixture_header.py') --check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$docker = Get-Command $DockerPath -ErrorAction SilentlyContinue
if (-not $docker) {
    throw "Docker executable '$DockerPath' was not found."
}

$runLabelArguments = @()
if ($env:HYDROBOX_SIMULATION_RUN_ID) {
    $runLabelArguments = @(
        '--label',
        "hydrobox.test_run=$($env:HYDROBOX_SIMULATION_RUN_ID)"
    )
}

& $docker.Source run --rm --pull never @runLabelArguments `
    --mount "type=bind,source=$repoRoot,target=/work" `
    -w /work `
    $Image `
    sh -lc 'set -eu; mkdir -p firmware/build/linux; COMMON="-std=c++17 -Wall -Wextra -Wpedantic -Werror -Ifirmware/include firmware/src/application.cpp firmware/src/protocol.cpp firmware/src/runtime.cpp"; g++ $COMMON firmware/tests/protocol_tests.cpp -o firmware/build/linux/firmware_protocol_tests; g++ $COMMON firmware/tests/runtime_tests.cpp -o firmware/build/linux/firmware_runtime_tests; g++ $COMMON firmware/tests/application_tests.cpp -o firmware/build/linux/firmware_application_tests; g++ $COMMON firmware/tests/runtime_trace.cpp -o firmware/build/linux/firmware_runtime_trace; firmware/build/linux/firmware_protocol_tests; firmware/build/linux/firmware_runtime_tests; firmware/build/linux/firmware_application_tests; firmware/build/linux/firmware_runtime_trace > firmware/build/runtime_trace.txt'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python (Join-Path $firmwareRoot 'tests\validate_runtime_trace.py') (Join-Path $firmwareRoot 'build\runtime_trace.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
