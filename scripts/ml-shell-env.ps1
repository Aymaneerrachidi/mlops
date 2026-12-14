# Dot-source this script before DVC or MLflow commands in the same PowerShell session.
$root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $root '.env'
if (-not (Test-Path -LiteralPath $envPath)) { throw 'Fichier .env absent.' }
$variables = @{}
Get-Content -LiteralPath $envPath | ForEach-Object {
    if ($_ -match '^(RUSTFS_ACCESS_KEY|RUSTFS_SECRET_KEY)=(.+)$') { $variables[$Matches[1]] = $Matches[2] }
}
if (-not $variables['RUSTFS_ACCESS_KEY'] -or -not $variables['RUSTFS_SECRET_KEY']) {
    throw 'Exécutez scripts/init-ml-env.ps1.'
}
$env:AWS_ACCESS_KEY_ID = $variables['RUSTFS_ACCESS_KEY']
$env:AWS_SECRET_ACCESS_KEY = $variables['RUSTFS_SECRET_KEY']
$env:AWS_DEFAULT_REGION = 'us-east-1'
$env:AWS_EC2_METADATA_DISABLED = 'true'
$env:MLFLOW_S3_ENDPOINT_URL = 'http://127.0.0.1:9000'
Write-Host 'Variables de connexion ML/DVC chargées pour ce terminal (valeurs non affichées).'
