param([Parameter(Mandatory = $true)][string]$BackupPath)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$absolute = [System.IO.Path]::GetFullPath((Join-Path $root $BackupPath))
if (-not (Test-Path -LiteralPath $absolute)) { throw "Fichier absent : $absolute" }
$values = @{}
Get-Content -LiteralPath '.env' | ForEach-Object { if ($_ -match '^([A-Z_]+)=(.*)$') { $values[$matches[1]] = $matches[2] } }
$container = docker compose -f compose.deploy.yaml ps -q db
if ($LASTEXITCODE -ne 0 -or -not $container) { throw 'Conteneur db absent.' }
$target = 'dini_restore_' + (Get-Date -Format 'yyyyMMddHHmmss')
docker compose -f compose.deploy.yaml exec -T db createdb -U $values['POSTGRES_USER'] $target
if ($LASTEXITCODE -ne 0) { throw 'Création de la base de vérification impossible.' }
docker cp $absolute "${container}:/tmp/dini-restore.dump"
if ($LASTEXITCODE -ne 0) { throw 'Copie de la sauvegarde impossible.' }
docker compose -f compose.deploy.yaml exec -T db pg_restore -U $values['POSTGRES_USER'] -d $target --no-owner --no-privileges /tmp/dini-restore.dump
if ($LASTEXITCODE -ne 0) { throw 'pg_restore a échoué.' }
docker compose -f compose.deploy.yaml exec -T db psql -U $values['POSTGRES_USER'] -d $target -tAc 'SELECT version_num FROM alembic_version'
if ($LASTEXITCODE -ne 0) { throw 'Vérification Alembic impossible.' }
$sourceCount = docker compose -f compose.deploy.yaml exec -T db psql -U $values['POSTGRES_USER'] -d $values['POSTGRES_DB'] -tAc 'SELECT count(*) FROM users'
if ($LASTEXITCODE -ne 0) { throw 'Lecture de la base source impossible.' }
$restoredCount = docker compose -f compose.deploy.yaml exec -T db psql -U $values['POSTGRES_USER'] -d $target -tAc 'SELECT count(*) FROM users'
if ($LASTEXITCODE -ne 0 -or $sourceCount.Trim() -ne $restoredCount.Trim()) { throw 'Le nombre de comptes restaurés diffère de la source.' }
docker compose -f compose.deploy.yaml exec -T db rm -f /tmp/dini-restore.dump | Out-Null
Write-Host "Restauration vérifiée dans la base $target : $($restoredCount.Trim()) comptes (base conservée pour inspection)."
