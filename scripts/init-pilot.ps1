$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$dir = Join-Path $root 'demo-private/pilot'
New-Item -ItemType Directory -Force -Path (Join-Path $dir 'invitations') | Out-Null
$envPath = Join-Path $dir '.env'
function New-PilotRandomValue {
    $bytes = New-Object byte[] 36
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
}
if (!(Test-Path -LiteralPath $envPath)) {
    $content = "PILOT_PASSWORD=$(New-PilotRandomValue)`nPILOT_SIGNING_KEY=$(New-PilotRandomValue)`n"
    [IO.File]::WriteAllText($envPath, $content, [Text.Encoding]::ASCII)
}
docker compose --env-file $envPath -f compose.pilot.yaml up -d --build
if ($LASTEXITCODE -ne 0) { throw 'Pilot startup failed' }
if (!(Get-ChildItem -LiteralPath (Join-Path $dir 'invitations') -Filter 'lot-*.txt')) {
    docker compose --env-file $envPath -f compose.pilot.yaml run --rm --no-deps invite
    if ($LASTEXITCODE -ne 0) { throw 'Invite creation failed' }
}
Write-Output 'Pilot on http://127.0.0.1:5180'
