$root = Split-Path -Parent $PSScriptRoot
$webFile = Join-Path $root 'apps/web/.env'
$mobileFile = Join-Path $root 'apps/mobile/.env'
if (-not (Test-Path -LiteralPath $webFile) -or -not (Test-Path -LiteralPath $mobileFile)) {
    throw 'Exécutez scripts/init-env.ps1 -LanIp <IP_DU_PC> avant ce contrôle.'
}
$web = ((Get-Content -LiteralPath $webFile | Where-Object { $_ -match '^VITE_API_URL=' }) -split '=', 2)[1].Trim()
$mobile = ((Get-Content -LiteralPath $mobileFile | Where-Object { $_ -match '^EXPO_PUBLIC_API_URL=' }) -split '=', 2)[1].Trim()
if (-not $web -or -not $mobile -or $web -ne $mobile) { throw 'Web et mobile ne visent pas la même API.' }
if ($mobile -match 'localhost|127\.0\.0\.1') { throw 'Le téléphone physique exige une adresse LAN du PC.' }
$health = Invoke-RestMethod -Uri "$web/health" -TimeoutSec 10
if ($health.status -ne 'ok' -or $health.database -ne 'ok') { throw 'Contrôle de santé incomplet.' }
Write-Host "API commune accessible depuis ce PC : $web/health"
Write-Host 'Vérification depuis le téléphone encore nécessaire : ouvrir cette URL dans son navigateur.'
