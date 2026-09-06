param(
    [string]$DockerPath = 'docker',
    [string]$Image = 'gcc:14.2.0-bookworm'
)

$ErrorActionPreference = 'Stop'
$edgeRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $edgeRoot '..')).Path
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
    -w /work/edge `
    $Image `
    sh -lc 'set -eu; mkdir -p ../firmware/build/linux; COMMON="-std=c++17 -Wall -Wextra -Wpedantic -Werror -I../firmware/include ../firmware/src/application.cpp ../firmware/src/protocol.cpp ../firmware/src/runtime.cpp"; g++ $COMMON ../firmware/tools/host_peer.cpp -o ../firmware/build/linux/firmware_host_peer; PYTHONPATH=src:. HYDROBOX_FIRMWARE_HOST_PEER=/work/firmware/build/linux/firmware_host_peer python3 -m unittest -v tests.integration.test_edge_firmware_process'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
