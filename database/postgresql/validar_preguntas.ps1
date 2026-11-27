[CmdletBinding()]
param(
    [string]$PsqlPath = "$env:ProgramFiles\PostgreSQL\19\bin\psql.exe",
    [string]$Servidor = "localhost",
    [int]$Puerto = 5434,
    [string]$Usuario = "postgres"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$SqlFile = Join-Path $ProjectRoot "data\evaluation\validar_preguntas_referencia.sql"
if (-not (Test-Path -LiteralPath $PsqlPath)) { throw "No se encontró psql en '$PsqlPath'." }
if (-not (Test-Path -LiteralPath $SqlFile)) { throw "No se encontró el archivo SQL: $SqlFile" }
Push-Location $ProjectRoot
try {
    Write-Host "Se ejecutarán consultas SELECT de referencia en tesis_onpe_2026."
    Write-Host "psql solicitará la contraseña de '$Usuario'; no la guardará en el script."
    & $PsqlPath -X -W -h $Servidor -p $Puerto -U $Usuario -d tesis_onpe_2026 -v ON_ERROR_STOP=1 -f $SqlFile
    if ($LASTEXITCODE -ne 0) { throw "Una consulta de referencia falló; revisa el ID que aparece antes del error." }
}
finally { Pop-Location }
