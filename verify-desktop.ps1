param(
    [string]$Image = "mariadb:10.6.23",
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
Set-Location $RepoRoot

$Python = @(
    (Join-Path $RepoRoot ".venv\Scripts\python.exe"),
    (Join-Path $RepoRoot ".venv/bin/python")
) | Where-Object { Test-Path $_ } | Select-Object -First 1

$CoreVerifier = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-core.ps1"
$ApplicationVerifier = Join-Path `
    $RepoRoot `
    "database\scripts\verify\verify-automation-repository.ps1"

if (-not $Python) {
    throw "No existe el Python del entorno virtual .venv."
}

foreach ($RequiredPath in @($CoreVerifier, $ApplicationVerifier)) {
    if (-not (Test-Path $RequiredPath)) {
        throw "No existe el verificador requerido: $RequiredPath"
    }
}

foreach ($CommandName in @("docker", "git")) {
    if (-not (Get-Command $CommandName -ErrorAction SilentlyContinue)) {
        throw "No se encontró el comando requerido: $CommandName"
    }
}

$OldQtPlatform = $env:QT_QPA_PLATFORM

try {
    $env:QT_QPA_PLATFORM = "offscreen"

    Write-Host ""
    Write-Host "============================================"
    Write-Host " HydroBox Desktop - Verificación completa"
    Write-Host "============================================"
    Write-Host ""

    Write-Host "=== Python y dependencias ==="
    & $Python --version
    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible ejecutar Python desde .venv."
    }

    & $Python -m pip check
    if ($LASTEXITCODE -ne 0) {
        throw "pip check detectó dependencias incompatibles."
    }

    Write-Host ""
    Write-Host "=== Compilación Python ==="
    & $Python -m compileall -q -f `
        config controllers models services views main.py tests
    if ($LASTEXITCODE -ne 0) {
        throw "compileall detectó errores."
    }

    Write-Host ""
    Write-Host "=== Higiene Git ==="
    git diff --check
    if ($LASTEXITCODE -ne 0) {
        throw "git diff --check detectó problemas."
    }
    git diff --cached --check
    if ($LASTEXITCODE -ne 0) {
        throw "git diff --cached --check detectó problemas."
    }

    Write-Host ""
    Write-Host "=== Core DB fresh + upgrade ==="
    & $CoreVerifier `
        -Image $Image `
        -KeepContainerOnFailure:$KeepContainerOnFailure
    if ($LASTEXITCODE -ne 0) {
        throw "Falló la verificación aislada del Core."
    }

    Write-Host ""
    Write-Host "=== Suite Python + DB aislada ==="
    & $ApplicationVerifier `
        -Image $Image `
        -KeepContainerOnFailure:$KeepContainerOnFailure
    if ($LASTEXITCODE -ne 0) {
        throw "Falló la suite integral del Desktop."
    }

    Write-Host ""
    Write-Host "============================================"
    Write-Host " HydroBox Desktop - VALIDADO"
    Write-Host "============================================"
}
finally {
    if ($null -eq $OldQtPlatform) {
        Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    }
    else {
        $env:QT_QPA_PLATFORM = $OldQtPlatform
    }
}
