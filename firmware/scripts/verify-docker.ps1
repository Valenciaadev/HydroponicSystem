param(
    [string]$PythonPath,
    [string]$DockerPath = 'docker',
    [string]$Image = 'gcc:14.2.0-bookworm'
)

$ErrorActionPreference = 'Stop'
$firmwareRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $firmwareRoot '..')).Path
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

& $PythonPath (Join-Path $firmwareRoot 'tests\generate_fixture_header.py') --check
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

$nativeBuildScript = @'
set -eu
mkdir -p firmware/build/linux
COMMON="-std=c++17 -Wall -Wextra -Wpedantic -Werror -Ifirmware/include firmware/src/application.cpp firmware/src/protocol.cpp firmware/src/runtime.cpp"
g++ $COMMON firmware/tests/protocol_tests.cpp -o firmware/build/linux/firmware_protocol_tests
g++ $COMMON firmware/tests/runtime_tests.cpp -o firmware/build/linux/firmware_runtime_tests
g++ $COMMON firmware/tests/application_tests.cpp -o firmware/build/linux/firmware_application_tests
g++ $COMMON firmware/tests/runtime_trace.cpp -o firmware/build/linux/firmware_runtime_trace
firmware/build/linux/firmware_protocol_tests
firmware/build/linux/firmware_runtime_tests
firmware/build/linux/firmware_application_tests
firmware/build/linux/firmware_runtime_trace > firmware/build/runtime_trace.txt
g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror firmware/tests/nano_runtime_peer.cpp -o firmware/build/linux/firmware_nano_peer
g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror firmware/tests/nano_boot_tests.cpp -o firmware/build/linux/firmware_nano_boot_tests
firmware/build/linux/firmware_nano_boot_tests
g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -Ifirmware/tests/arduino_fakes -D__AVR_ATmega328P__ firmware/tests/nano_sketch_disabled_tests.cpp -o firmware/build/linux/firmware_nano_disabled_tests
firmware/build/linux/firmware_nano_disabled_tests
HYDROBOX_NANO_PEER="$PWD/firmware/build/linux/firmware_nano_peer" python3 -B firmware/tests/test_nano_runtime.py -v
'@
$nativeBuildScript = $nativeBuildScript.Replace("`r`n", "`n")
& $docker.Source run --rm --pull never @runLabelArguments `
    --mount "type=bind,source=$repoRoot,target=/work" `
    -w /work `
    $Image `
    sh -lc $nativeBuildScript
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $PythonPath (Join-Path $firmwareRoot 'tests\validate_runtime_trace.py') (Join-Path $firmwareRoot 'build\runtime_trace.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
