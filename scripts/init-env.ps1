param(
    [Parameter(Mandatory = $true)]
    [string]$LanIp
)

$address = $null
if (-not [System.Net.IPAddress]::TryParse($LanIp, [ref]$address) -or $address.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) {
    throw 'LanIp doit être une adresse IPv4 du PC accessible depuis le téléphone.'
}

$root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $root '.env'
if (Test-Path -LiteralPath $envPath) {
    Write-Host '.env existe déjà : aucun secret modifié. Vérifiez CORS_ORIGINS si votre IP a changé.'
} else {
    function New-HexSecret {
        $bytes = New-Object byte[] 32
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        return (-join ($bytes | ForEach-Object { $_.ToString('x2') }))
    }
    $password = New-HexSecret
    $jwt = New-HexSecret
    $config = @(
        'POSTGRES_DB=dini_meak',
        'POSTGRES_USER=dini_meak',
        "POSTGRES_PASSWORD=$password",
        "DATABASE_URL=postgresql+psycopg://dini_meak:$password@localhost:55432/dini_meak",
        "JWT_SECRET=$jwt",
        "CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://${LanIp}:5173",
        "API_PUBLIC_URL=http://${LanIp}:8000",
        'ACCESS_TOKEN_MINUTES=15',
        'REFRESH_TOKEN_DAYS=14',
        'OSRM_BASE_URL=https://router.project-osrm.org'
    )
    [System.IO.File]::WriteAllLines($envPath, $config)
    Write-Host '.env créé avec secrets aléatoires (valeurs non affichées).'
}

$existing = [System.IO.File]::ReadAllText($envPath)
if ($existing -notmatch '(?m)^API_PUBLIC_URL=') {
    [System.IO.File]::AppendAllText($envPath, "`nAPI_PUBLIC_URL=http://${LanIp}:8000`n")
}
[System.IO.File]::WriteAllText((Join-Path $root 'apps/web/.env'), "VITE_API_URL=http://${LanIp}:8000`n")
[System.IO.File]::WriteAllText((Join-Path $root 'apps/mobile/.env'), "EXPO_PUBLIC_API_URL=http://${LanIp}:8000`n")
Write-Host 'Web et mobile configurés pour la même API LAN.'
