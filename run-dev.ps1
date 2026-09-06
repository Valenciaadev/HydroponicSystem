$ErrorActionPreference = "Stop"

$RootDir = $PSScriptRoot
Set-Location $RootDir

$Python = Join-Path $RootDir ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Host "ERROR: no existe el entorno virtual en:"
    Write-Host "  $RootDir\.venv"
    exit 1
}

# ----------------------------------------------------------
# Guardar entorno actual
# ----------------------------------------------------------

$OldMode = $env:HYDROBOX_MODE
$OldJetsonModel = $env:JETSON_MODEL_NAME

try {
    # ------------------------------------------------------
    # Plataforma Windows
    # ------------------------------------------------------

    Remove-Item Env:JETSON_MODEL_NAME -ErrorAction SilentlyContinue

    # ------------------------------------------------------
    # Runtime HydroponicSystem
    # ------------------------------------------------------

    $env:HYDROBOX_MODE = "development"

    Write-Host "Launcher: development"
    Write-Host "Plataforma: windows"

    if ($null -eq $env:HYDROBOX_CAMERA_ENABLED) {
        Write-Host "Camara: auto"
    }
    else {
        Write-Host "Camara: $env:HYDROBOX_CAMERA_ENABLED"
    }

    Write-Host "Hardware fisico: no disponible desde Desktop; usar Edge"

    & $Python "main.py"
    $ExitCode = $LASTEXITCODE
}
finally {
    if ($null -eq $OldMode) {
        Remove-Item Env:HYDROBOX_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:HYDROBOX_MODE = $OldMode
    }

    if ($null -eq $OldJetsonModel) {
        Remove-Item Env:JETSON_MODEL_NAME -ErrorAction SilentlyContinue
    }
    else {
        $env:JETSON_MODEL_NAME = $OldJetsonModel
    }
}

exit $ExitCode
