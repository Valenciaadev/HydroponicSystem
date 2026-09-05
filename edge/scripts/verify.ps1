param(
    [Parameter(Mandatory = $true)]
    [string]$PythonPath,
    [switch]$AllowUnsupportedPython
)

$ErrorActionPreference = 'Stop'
$edgeRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$sourceRoot = Join-Path $edgeRoot 'src'

if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
    throw 'PythonPath does not identify an executable file.'
}

$version = & $PythonPath -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($version -ne '3.10' -and -not $AllowUnsupportedPython) {
    throw "HydroBox Edge requires CPython 3.10; received $version."
}
if ($version -ne '3.10') {
    Write-Warning "Compatibility-only run on Python $version; release baseline remains 3.10."
}

$previousPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $sourceRoot
    & $PythonPath -m compileall -q -f $sourceRoot (Join-Path $edgeRoot 'tests')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $PythonPath -m unittest discover -v -s (Join-Path $edgeRoot 'tests') -t $edgeRoot
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    $env:PYTHONPATH = $previousPythonPath
}
