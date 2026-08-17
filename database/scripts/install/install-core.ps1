param(
    [string]$ContainerName = "hydrobox-mariadb-dev"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (
    Resolve-Path (
        Join-Path $PSScriptRoot "..\..\.."
    )
).Path

$DatabaseRoot = Join-Path $RepoRoot "database"

$CreateDatabaseFile = Join-Path `
    $DatabaseRoot `
    "scripts\init\00_create_database.sql"

if (-not (Test-Path $CreateDatabaseFile)) {
    throw "No existe: $CreateDatabaseFile"
}

$running = docker inspect `
    -f '{{.State.Running}}' `
    $ContainerName `
    2>$null

if (
    $LASTEXITCODE -ne 0 -or
    $running.Trim() -ne "true"
) {
    throw "El contenedor '$ContainerName' no existe o no está ejecutándose."
}

function Invoke-HydroBoxSqlFile {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $relativePath = [System.IO.Path]::GetRelativePath(
        $RepoRoot,
        $Path
    )

    Write-Host ""
    Write-Host ">>> Ejecutando: $relativePath"

    Get-Content $Path -Raw |
        docker exec -i $ContainerName `
            sh -lc '
                if [ -n "$MARIADB_ROOT_PASSWORD" ]; then
                    mariadb -uroot -p"$MARIADB_ROOT_PASSWORD"
                else
                    mariadb -uroot
                fi
            '

    if ($LASTEXITCODE -ne 0) {
        throw "Falló el archivo SQL: $relativePath"
    }

    Write-Host "    OK"
}

$Stages = @(
    @{
        Name = "Inicialización"
        Path = Join-Path $DatabaseRoot "scripts\init"
    },
    @{
        Name = "Tablas"
        Path = Join-Path $DatabaseRoot "core\ddl\tables"
    },
    @{
        Name = "Funciones"
        Path = Join-Path $DatabaseRoot "core\ddl\functions"
    },
    @{
        Name = "Procedimientos"
        Path = Join-Path $DatabaseRoot "core\ddl\procedures"
    },
    @{
        Name = "Triggers"
        Path = Join-Path $DatabaseRoot "core\ddl\triggers"
    },
    @{
        Name = "Views"
        Path = Join-Path $DatabaseRoot "core\ddl\views"
    },
    @{
        Name = "Catálogos"
        Path = Join-Path $DatabaseRoot "core\dml\catalogs"
    },
    @{
        Name = "Seeds"
        Path = Join-Path $DatabaseRoot "core\dml\seeds"
    }
)

Write-Host ""
Write-Host "============================================"
Write-Host " HydroBox DB v2 - Instalación Core"
Write-Host "============================================"
Write-Host "Contenedor: $ContainerName"
Write-Host ""

foreach ($Stage in $Stages) {

    Write-Host ""
    Write-Host "=== $($Stage.Name) ==="

    if (-not (Test-Path $Stage.Path)) {
        Write-Host "Sin directorio. Se omite."
        continue
    }

    $Files = @(
        Get-ChildItem `
            -Path $Stage.Path `
            -File `
            -Filter "*.sql" |
        Sort-Object Name
    )

    if ($Files.Count -eq 0) {
        Write-Host "Sin archivos SQL. Se omite."
        continue
    }

    foreach ($File in $Files) {
        Invoke-HydroBoxSqlFile -Path $File.FullName
    }
}

Write-Host ""
Write-Host "============================================"
Write-Host " Instalación Core completada correctamente"
Write-Host "============================================"
