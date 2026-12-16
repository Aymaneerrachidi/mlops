param([string]$LanIp, [switch]$Mobile)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$priorApi = $env:API_PUBLIC_URL
$priorOrigins = $env:CORS_ORIGINS
$priorMobile = $env:EXPO_PUBLIC_API_URL
try {
  $candidates = @([System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
    Where-Object { $_.OperationalStatus -eq 'Up' -and $_.GetIPProperties().GatewayAddresses.Count -gt 0 } |
    ForEach-Object { $_.GetIPProperties().UnicastAddresses } |
    ForEach-Object { $_.Address.IPAddressToString } |
    Where-Object { $_ -match '^(192\.168\.|10\.|172\.(1[6-9]|2[0-9]|3[01])\.)' })
  if (!$LanIp -and $candidates.Count -eq 1) { $LanIp = $candidates[0] }
  if (!$LanIp -or $LanIp -notin $candidates) { throw "Choose a private adapter with -LanIp from $candidates" }
  $env:API_PUBLIC_URL = "http://${LanIp}:8000"
  $env:EXPO_PUBLIC_API_URL = $env:API_PUBLIC_URL
  $env:CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://${LanIp}:5173"
  docker compose -f compose.deploy.yaml up -d --build --wait web
  if ($LASTEXITCODE) { throw "Docker Compose did not start the demo" }
  $health = Invoke-RestMethod "$env:API_PUBLIC_URL/health" -TimeoutSec 8
  if ($health.database -ne 'ok') { throw "Database not ready" }
  Write-Output "Demo on PC http://127.0.0.1:5173"
  Write-Output "Same private network http://${LanIp}:5173"
  if ($Mobile) {
    npm run mobile
    if ($LASTEXITCODE) { throw 'Expo failed' }
  }
} finally {
  $env:API_PUBLIC_URL = $priorApi
  $env:CORS_ORIGINS = $priorOrigins
  $env:EXPO_PUBLIC_API_URL = $priorMobile
  Pop-Location
}
