# Deploys plugin\build\Release\LocalRankedPlugin.dll into BakkesMod's real data folder (+ plugins.cfg line).
# Runs the worker through explorer.exe so it is outside the Claude desktop app's MSIX file redirection (and not elevated),
# then waits for its result. Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\deploy_plugin.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root 'logs\deploy_plugin.log'
if (Test-Path $log) { Remove-Item $log }
Start-Process explorer.exe -ArgumentList ('"' + (Join-Path $PSScriptRoot 'deploy_plugin.bat') + '"')
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    if ((Test-Path $log) -and (Select-String -Path $log -Pattern 'DEPLOY-(OK|FAIL)' -Quiet)) { break }
    Start-Sleep -Milliseconds 500
}
if (-not (Test-Path $log)) { Write-Host 'deploy: worker did not start (no logs\deploy_plugin.log)'; exit 1 }
Get-Content $log | Where-Object { $_ } | ForEach-Object { Write-Host "deploy: $_" }
if (Select-String -Path $log -Pattern 'DEPLOY-OK' -Quiet) { exit 0 } else { exit 1 }
