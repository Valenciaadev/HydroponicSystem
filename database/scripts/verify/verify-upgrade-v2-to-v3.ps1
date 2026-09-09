param(
    [string]$Image = "mariadb:10.6.23",
    [switch]$KeepContainerOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (
    Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
).Path

$DatabaseRoot = Join-Path $RepoRoot "database"
$MigrationFile = Join-Path `
    $DatabaseRoot `
    "core\migrations\003_automation_scheduling.sql"
foreach ($RequiredPath in @($MigrationFile)) {
    if (-not (Test-Path $RequiredPath)) {
        throw "No existe el recurso requerido: $RequiredPath"
    }
}

$TestContainer = (
    "hydrobox-db-v3-upgrade-test-" +
    (Get-Date -Format "yyyyMMddHHmmss") +
    "-" +
    ([guid]::NewGuid().ToString("N").Substring(0, 6))
)

$ContainerCreated = $false
$Succeeded = $false

function Invoke-ContainerSqlFile {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    $relativePath = [System.IO.Path]::GetRelativePath(
        $RepoRoot,
        $Path
    )

    Write-Host ">>> Ejecutando: $relativePath"

    Get-Content $Path -Raw |
        docker exec -i $TestContainer `
            sh -lc 'mariadb -uroot'

    if ($LASTEXITCODE -ne 0) {
        throw "Falló el archivo SQL: $relativePath"
    }
}

function Invoke-SortedSqlDirectory {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    if (-not (Test-Path $Path)) {
        return
    }

    foreach ($File in @(
        Get-ChildItem -Path $Path -File -Filter "*.sql" |
            Where-Object { $_.Name -ne "01_sync_event_receipts_immutable.sql" } |
            Sort-Object Name
    )) {
        Invoke-ContainerSqlFile -Path $File.FullName
    }
}

try {
    Write-Host ""
    Write-Host "============================================"
    Write-Host " HydroBox DB - Upgrade aislado v2 -> v3"
    Write-Host "============================================"
    Write-Host "Contenedor: $TestContainer"
    Write-Host ""

    docker run -d `
        --name $TestContainer `
        -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 `
        $Image |
        Out-Null

    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible crear el contenedor temporal."
    }

    $ContainerCreated = $true
    $ready = $false

    for ($i = 1; $i -le 60; $i++) {
        $serverState = docker exec $TestContainer `
            mariadb -uroot -N -B `
            -e "SELECT @@port, @@skip_networking;" `
            2>$null

        if ($LASTEXITCODE -eq 0) {
            $parts = $serverState -split "`t"

            if (
                $parts.Count -eq 2 -and
                $parts[0] -eq "3306" -and
                $parts[1] -eq "0"
            ) {
                $ready = $true
                break
            }
        }

        Start-Sleep -Seconds 1
    }

    if (-not $ready) {
        throw "MariaDB no estuvo lista después de 60 segundos."
    }

    Write-Host "=== Construyendo baseline Core v2 ==="

    Invoke-ContainerSqlFile -Path (
        Join-Path $DatabaseRoot "scripts\init\00_create_database.sql"
    )

    $V2TableFiles = @(
        Get-ChildItem `
            -Path (Join-Path $DatabaseRoot "core\ddl\tables") `
            -File `
            -Filter "*.sql" |
        Where-Object {
            $_.BaseName -match '^(\d+)_' -and
            [int]$Matches[1] -le 17
        } |
        Sort-Object Name
    )

    if ($V2TableFiles.Count -ne 17) {
        throw (
            "Baseline v2 inesperado: se encontraron " +
            "$($V2TableFiles.Count) tablas, se esperaban 17."
        )
    }

    foreach ($File in $V2TableFiles) {
        Invoke-ContainerSqlFile -Path $File.FullName
    }

    foreach ($RelativeDirectory in @(
        "core\ddl\functions",
        "core\ddl\procedures",
        "core\ddl\triggers",
        "core\ddl\views",
        "core\dml\catalogs"
    )) {
        Invoke-SortedSqlDirectory -Path (
            Join-Path $DatabaseRoot $RelativeDirectory
        )
    }

    Invoke-ContainerSqlFile -Path (
        Join-Path $DatabaseRoot "core\dml\seeds\01_actuator_states.sql"
    )

    $V2VersionSql = @"
USE ``hydrobox``;
INSERT INTO ``schema_versions``
    (``version_number``, ``version_key``, ``description``)
VALUES
    (1, 'core-v2-initial',
     'Versión inicial del esquema Core de HydroBox v2.'),
    (2, 'core-v2-single-active-cycle',
     'Garantiza un único ciclo de cultivo activo en HydroBox.');
"@

    $V2VersionSql |
        docker exec -i $TestContainer sh -lc 'mariadb -uroot'

    if ($LASTEXITCODE -ne 0) {
        throw "No fue posible registrar el baseline de versiones v2."
    }

    $PreUpgradeState = docker exec $TestContainer `
        mariadb -uroot -N -B `
        -e "SELECT COUNT(*), MAX(version_number) FROM hydrobox.schema_versions;"

    if ($LASTEXITCODE -ne 0 -or $PreUpgradeState -ne "2`t2") {
        throw "El baseline previo a migration 003 no corresponde a Core v2."
    }

    Write-Host "OK: baseline Core v2 confirmado."
    Write-Host ""
    Write-Host "=== Aplicando migration 003 ==="

    Invoke-ContainerSqlFile -Path $MigrationFile

    Write-Host ""
    Write-Host "=== Validando resultado Core v3 ==="

    $V3State = docker exec $TestContainer `
        mariadb -uroot -N -B `
        -e "SELECT (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_TYPE='BASE TABLE'), (SELECT COUNT(*) FROM hydrobox.schema_versions), (SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME='automation_rules' AND COLUMN_NAME='version'), (SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='hydrobox' AND TABLE_NAME='dosing_requests');"

    if ($LASTEXITCODE -ne 0 -or $V3State -ne "21`t3`t0`t0") {
        throw "Migration 003 no produjo el baseline estructural Core v3 esperado."
    }

    $VersionKey = docker exec $TestContainer `
        mariadb -uroot -N -B `
        -e "SELECT version_key FROM hydrobox.schema_versions WHERE version_number = 3;"

    if (
        $LASTEXITCODE -ne 0 -or
        $VersionKey -ne "core-v3-automation-scheduling"
    ) {
        throw "Migration 003 no registró correctamente Core v3."
    }

    $Succeeded = $true

    Write-Host ""
    Write-Host "============================================"
    Write-Host " Upgrade Core v2 -> v3 validado"
    Write-Host "============================================"
}
finally {
    if ($ContainerCreated) {
        if (-not $Succeeded -and $KeepContainerOnFailure) {
            Write-Host "Contenedor de diagnóstico conservado:"
            Write-Host $TestContainer
        }
        else {
            Write-Host "Eliminando contenedor temporal de upgrade..."
            docker rm -f $TestContainer 2>$null | Out-Null
            Write-Host "OK: contenedor temporal eliminado."
        }
    }
}
