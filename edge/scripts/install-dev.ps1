param(
    [Parameter(Mandatory = $true)]
    [string]$PythonPath,
    [string]$VenvPath,
    [string]$WheelhousePath
)

$ErrorActionPreference = 'Stop'
$edgeRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
    throw 'PythonPath does not identify an executable file.'
}
$version = & $PythonPath -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($version -ne '3.10') {
    throw "HydroBox Edge DEV requires CPython 3.10; received $version."
}
if ([string]::IsNullOrWhiteSpace($VenvPath)) {
    $VenvPath = Join-Path $edgeRoot '.venv'
}
$resolvedVenv = [System.IO.Path]::GetFullPath($VenvPath)
if (-not (Test-Path -LiteralPath $resolvedVenv)) {
    & $PythonPath -m venv $resolvedVenv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
$venvPython = Join-Path $resolvedVenv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    throw 'VenvPath exists but is not a Windows Python virtual environment.'
}
$sitePackages = & $venvPython -c "import sysconfig; print(sysconfig.get_path('purelib'))"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$sourceRoot = Join-Path $edgeRoot 'src'
$lockPath = Join-Path $edgeRoot 'requirements\lock-py310-dev.txt'
$pipArguments = @('-m', 'pip', 'install', '--require-hashes', '-r', $lockPath)
if (-not [string]::IsNullOrWhiteSpace($WheelhousePath)) {
    $resolvedWheelhouse = (Resolve-Path -LiteralPath $WheelhousePath).Path
    $pipArguments += @('--no-index', '--find-links', $resolvedWheelhouse)
}
& $venvPython @pipArguments
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Set-Content -LiteralPath (Join-Path $sitePackages 'hydrobox_edge_dev.pth') -Value $sourceRoot -Encoding ascii
& $venvPython -m pip check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $venvPython -c "import hydrobox_edge; print('HydroBox Edge DEV install OK')"
exit $LASTEXITCODE
