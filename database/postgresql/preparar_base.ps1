[CmdletBinding()]
param(
    [string]$PsqlPath = "$env:ProgramFiles\PostgreSQL\19\bin\psql.exe",
    [string]$Servidor = "localhost",
    [int]$Puerto = 5434,
    [string]$Usuario = "postgres"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$SqlFile = Join-Path $ProjectRoot "database\postgresql\01_crear_cargar_y_modelar.sql"
if (-not (Test-Path -LiteralPath $PsqlPath)) {
    throw "No se encontró psql en '$PsqlPath'. Indica la ruta correcta con -PsqlPath."
}
if (-not (Test-Path -LiteralPath $SqlFile)) {
    throw "No se encontró el archivo SQL: $SqlFile"
}

Push-Location $ProjectRoot
try {
    Write-Host "Se creará y cargará la base tesis_onpe_2026 en PostgreSQL."
    Write-Host "psql solicitará la contraseña del usuario '$Usuario'; no la guardará en este script."
    & $PsqlPath -X -W -h $Servidor -p $Puerto -U $Usuario -d postgres -v ON_ERROR_STOP=1 -f $SqlFile
    if ($LASTEXITCODE -ne 0) {
        throw "La carga terminó con código $LASTEXITCODE. Revisa el mensaje de psql antes de volver a ejecutar."
    }
    Write-Host "Carga completa. Base de datos: tesis_onpe_2026"
}
finally {
    Pop-Location
}
