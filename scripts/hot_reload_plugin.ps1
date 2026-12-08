# Hot reload LocalRankedPlugin into the running game (no restart). Build first: scripts\build_plugin.ps1 -NoDeploy
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\hot_reload_plugin.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root 'logs\hot_reload.log'
if (Test-Path $log) { Remove-Item $log }
Start-Process explorer.exe -ArgumentList ('"' + (Join-Path $PSScriptRoot 'hot_reload.bat') + '"')
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    if ((Test-Path $log) -and (Select-String -Path $log -Pattern 'RELOAD-(OK|FAIL)' -Quiet)) { break }
    Start-Sleep -Milliseconds 500
}
if (-not (Test-Path $log)) { Write-Host 'reload: worker did not start (no logs\hot_reload.log)'; exit 1 }
Get-Content $log | Where-Object { $_ } | ForEach-Object { Write-Host "reload: $_" }
if (Select-String -Path $log -Pattern 'RELOAD-OK' -Quiet) { exit 0 } else { exit 1 }
