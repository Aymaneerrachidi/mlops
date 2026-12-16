param([switch]$Offline,[switch]$Check,[switch]$Mobile)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
function Show-LocalDemo {
    foreach ($file in 'soutenance/Atelier/Dini-Meak-App.mp4','soutenance/Atelier/Dini-Meak-Soutenance.pdf','soutenance/Soutenance/Dini-Meak.mp4','soutenance/Soutenance/Dini-Meak-Soutenance.pdf','soutenance/Defense/Dini-Meak.mp4','soutenance/Defense/Dini-Meak.pdf','validation/preuves-cycle/Cycle-MLOps.pdf') {
        if ((Test-Path -LiteralPath $file) -and (Get-Item -LiteralPath $file).Length -gt 4096) {
            Write-Output "Local backup ready ($file)"
            if (!$Check) { Invoke-Item -LiteralPath $file }
            return
        }
    }
    throw 'No local backup available'
}
if ($Offline) { Show-LocalDemo; exit 0 }
function Test-LocalDemo {
    try {
        $api = Invoke-RestMethod http://127.0.0.1:8000/health -TimeoutSec 4
        $web = Invoke-WebRequest http://127.0.0.1:5173 -UseBasicParsing -TimeoutSec 4
        return ($api.database -eq 'ok' -and $web.StatusCode -eq 200)
    } catch { return $false }
}
try {
    if (!(Test-LocalDemo)) {
        docker compose -f compose.deploy.yaml up -d --no-build --pull never --wait --wait-timeout 120 web prometheus
        if ($LASTEXITCODE -or !(Test-LocalDemo)) { throw 'Services unavailable' }
    }
    Write-Output 'Web, API and database ready'
    if ($Mobile) {
        $entry = Get-Content apps/mobile/.env | Where-Object {$_ -match '^EXPO_PUBLIC_API_URL=http://[0-9.]+:8000$'} | Select-Object -First 1
        if (!$entry) { throw 'Configure Expo LAN address first' }
        $ip = ([uri]($entry.Split('=')[1])).Host
        if (!(Get-NetIPAddress -AddressFamily IPv4 -IPAddress $ip -ErrorAction SilentlyContinue)) { throw 'Expo LAN address changed' }
        if ((Invoke-RestMethod "http://$($ip):8000/health" -TimeoutSec 4).database -ne 'ok') { throw 'LAN API unavailable' }
        $status = Invoke-WebRequest "http://$($ip):8081/status" -UseBasicParsing -TimeoutSec 4
        if ([Text.Encoding]::UTF8.GetString($status.RawContentStream.ToArray()) -notmatch 'packager-status:running') { throw 'Expo unavailable' }
        Write-Output "Expo exp://$($ip):8081"
    }
    if ($Check) { python -X utf8 scripts/demo-show.py --check --admin }
    else { python -X utf8 scripts/demo-show.py --admin }
    if ($LASTEXITCODE) { throw 'Demo accounts unavailable' }
} catch {
    Write-Warning 'Live demo unavailable. Use local recording.'
    Show-LocalDemo
    exit 1
}
