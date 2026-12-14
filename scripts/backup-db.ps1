param([string]$OutputPath = "backups/dini-$(Get-Date -Format 'yyyyMMdd-HHmmss').dump")
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path -LiteralPath '.env')) { throw 'Initialisez .env.' }
$values = @{}
Get-Content -LiteralPath '.env' | ForEach-Object { if ($_ -match '^([A-Z_]+)=(.*)$') { $values[$matches[1]] = $matches[2] } }
$container = docker compose -f compose.deploy.yaml ps -q db
if ($LASTEXITCODE -ne 0 -or -not $container) { throw 'Conteneur db absent.' }
$absolute = [System.IO.Path]::GetFullPath((Join-Path $root $OutputPath))
if (Test-Path -LiteralPath $absolute) { throw "La sauvegarde existe déjà : $absolute" }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $absolute) | Out-Null
docker compose -f compose.deploy.yaml exec -T db pg_dump -U $values['POSTGRES_USER'] -d $values['POSTGRES_DB'] -Fc -f /tmp/dini-backup.dump
if ($LASTEXITCODE -ne 0) { throw 'pg_dump a échoué.' }
docker cp "${container}:/tmp/dini-backup.dump" $absolute
if ($LASTEXITCODE -ne 0) { throw 'docker cp a échoué.' }
docker compose -f compose.deploy.yaml exec -T db rm -f /tmp/dini-backup.dump | Out-Null
Write-Host "Sauvegarde créée : $absolute"
