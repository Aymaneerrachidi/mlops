param([string]$Serial, [switch]$Expo, [switch]$Disconnect)
$ErrorActionPreference='Stop'
$adb=Join-Path $env:LOCALAPPDATA 'Android/Sdk/platform-tools/adb.exe'
if (!(Test-Path -LiteralPath $adb)) { throw 'Android SDK platform-tools required' }
$devices=@(& $adb devices | ForEach-Object {if ($_ -match '^(\S+)\s+device$') { $Matches[1] }})
if (!$Serial -and $devices.Count -eq 1) { $Serial = $devices[0] }
if (!$Serial -or $Serial -notin $devices) { throw 'Connect one authorized Android phone by USB or provide -Serial.' }
$ports = @(5180)
if ($Expo) { $ports += 8081 }
if (!$Disconnect) {
    $health = Invoke-RestMethod 'http://127.0.0.1:5180/api/health'
    if ($health.status -ne 'ok') {throw 'Pilot offline'}
}
foreach ($port in $ports) {
    if ($Disconnect) { & $adb -s $Serial reverse --remove "tcp:$port" }
    else { & $adb -s $Serial reverse --no-rebind "tcp:$port" "tcp:$port" }
    if ($LASTEXITCODE -ne 0) { throw "Check adb reverse for port $port" }
}
if ($Disconnect) {return}
Write-Output 'Android browser: http://127.0.0.1:5180'
if ($Expo) {
    Set-Location (Join-Path $PSScriptRoot '../apps/mobile')
    $env:EXPO_PUBLIC_API_URL='http://127.0.0.1:5180/api'
    $env:EXPO_PUBLIC_PRIVATE_PILOT='true'
    npx expo start --localhost --port 8081 --clear
}
