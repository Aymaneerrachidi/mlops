$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $root '.env'
if (-not (Test-Path -LiteralPath $envPath)) { throw 'Exécutez d’abord scripts/init-env.ps1.' }
$existing = Get-Content -LiteralPath $envPath
function New-RandomHex {
    $bytes = New-Object byte[] 32
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) } finally { $generator.Dispose() }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}
foreach ($name in @('RUSTFS_ACCESS_KEY', 'RUSTFS_SECRET_KEY')) {
    if (-not ($existing | Where-Object { $_ -match "^$name=" })) {
        Add-Content -LiteralPath $envPath -Value "$name=$(New-RandomHex)"
    }
}
Write-Host 'Identifiants RustFS locaux configurés dans .env (valeurs non affichées).'
