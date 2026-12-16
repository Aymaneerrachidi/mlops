# Run in Windows PowerShell 5.1. The notebook reads the UTF-16 flow log.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$proof = 'ml/men/local/phase3-proof'
$null = New-Item -ItemType Directory -Path "$proof/local" -Force
foreach ($name in 'flow.py','addresses.csv','candidate.json','explain.py','lime_region.py') {
    Copy-Item "ml/men/$name" $proof
}
Copy-Item ml/serving/men/region.joblib "$proof/local"
$env:PYTHONUTF8 = '1'
$ErrorActionPreference = 'Continue'
foreach ($name in 'flow','explain','lime_region') {
    & ml/men/local/tools/Scripts/python.exe "$proof/$name.py" *> "$proof/$name.log"
    if ($LASTEXITCODE -ne 0) { throw "Failure in $name. See $proof/$name.log" }
    Write-Output "PASS $name"
}
