# Local checks use disposable PostGIS and the existing DVC snapshots. No public deployment.
param([switch]$Deploy)
$ErrorActionPreference='Continue'
$root=Split-Path -Parent $PSScriptRoot
Set-Location $root
$null=New-Item -ItemType Directory -Force -Path ml/men/local/phase3-proof
function Confirm-Command([string]$title){
  if($LASTEXITCODE -ne 0){throw "Failed: $title"}
  Write-Output "PASS $title"
}
node scripts/check-native-text.cjs
Confirm-Command 'JSX'
npm run check:mobile
Confirm-Command 'TypeScript mobile'
npm run lint -w @dini/mobile
Confirm-Command 'Expo ESLint'
npm run build:web
Confirm-Command 'React web'
python scripts/check-release.py
Confirm-Command 'Versioned selection'
if ((Get-FileHash validation/nyc-release.csv).Hash -ne (Get-FileHash ml/reports/comparison.csv).Hash){throw 'NYC release differs from DVC'}
python scripts/verify-defense.py
Confirm-Command 'MLflow, DVC fingerprints and scores'
docker run --rm --network none --entrypoint /bin/promtool -v "${root}/ops:/checks:ro" prom/prometheus:v3.5.0 test rules /checks/alerts.test.yml
Confirm-Command 'Prometheus synthetic alert rules'
Push-Location services/api
$env:POSTGRES_PASSWORD=[guid]::NewGuid().ToString('N')
$env:JWT_SECRET=[guid]::NewGuid().ToString('N')
$id=docker run --rm -d -e POSTGRES_PASSWORD -p 127.0.0.1::5432 postgis/postgis:17-3.5
if(!$id){throw 'isolated DB unavailable'}
try{
$port=(docker port $id 5432/tcp).Split(':')[-1]
$env:DATABASE_URL="postgresql+psycopg://postgres:$env:POSTGRES_PASSWORD@127.0.0.1:$port/postgres"
foreach($i in 1..35){docker exec $id pg_isready -h 127.0.0.1 -U postgres *> $null; if($LASTEXITCODE -eq 0){break}; Start-Sleep -Seconds 1}
.\.venv\Scripts\python.exe -m alembic upgrade head *> ../../ml/men/local/phase3-proof/migrate.log
if($LASTEXITCODE -ne 0){throw 'migration failed'}
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests *> ../../ml/men/local/phase3-proof/pytest.log

Confirm-Command 'FastAPI tests on isolated PostGIS'
Get-Content ../../ml/men/local/phase3-proof/pytest.log -Tail 1
} finally { docker stop $id | Out-Null; Pop-Location }
if ($Deploy) {
  & "$PSScriptRoot/deploy-menps.ps1"
  Write-Output "PASS Kubernetes Deployment and Service"
}
