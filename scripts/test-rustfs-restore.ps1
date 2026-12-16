$ErrorActionPreference='Stop'
. ./scripts/ml-shell-env.ps1
$dir=Join-Path ([IO.Path]::GetTempPath()) ("dini-restore-"+[guid]::NewGuid().ToString("N"))
$null=New-Item -ItemType Directory -Path "$dir/ml/men"
$exe=(Resolve-Path ml/.venv/Scripts/dvc.exe).Path
Copy-Item ml/men/*.dvc "$dir/ml/men/"
$cfg=(Resolve-Path .dvc/config).Path
$source=(Resolve-Path ml/men).Path
Push-Location $dir
try {
  & $exe init --no-scm --quiet
  if ($LASTEXITCODE) {throw 'DVC init'}
  Copy-Item $cfg .dvc/config
  & $exe config --local core.no_scm true
  if ($LASTEXITCODE) {throw 'Isolated DVC configuration'}
  & $exe pull --quiet ml/men/menps_2026.xlsx.dvc ml/men/addresses.csv.dvc
  if ($LASTEXITCODE) {throw 'DVC pull'}
  foreach($name in 'menps_2026.xlsx','addresses.csv'){
    $hash=(Get-FileHash "ml/men/$name").Hash
    if ($hash -ne (Get-FileHash "$source/$name").Hash) { throw "Mismatch $name" }
    Write-Output "$name | DVC pull OK | SHA-256 $hash"
  }
} finally { Pop-Location }