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

& $docker.Source run --rm `
    --mount "type=bind,source=$repoRoot,target=/work" `
    -w /work `
    $Image `
    sh -lc 'mkdir -p firmware/build/linux && g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -Ifirmware/include firmware/src/protocol.cpp firmware/tests/protocol_tests.cpp -o firmware/build/linux/firmware_protocol_tests && firmware/build/linux/firmware_protocol_tests'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
