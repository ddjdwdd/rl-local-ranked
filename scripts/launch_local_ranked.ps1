# One-click Local Ranked launcher (Phase 5A).
# 1) BakkesMod running  2) RLBotServer v5 + Rocket League (-rlbot) running, in the main menu  3) wait for the plugin's AUTO-READY line.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$log = Join-Path $root 'logs\ue3\plugin.log'
$bm = 'D:\BakkesMod\BakkesMod.exe'
$env:TEMP = 'D:\ranked mode\tmp'; $env:TMP = $env:TEMP

function Say($m) { Write-Host ("[{0}] {1}" -f (Get-Date -Format HH:mm:ss), $m) }

if (-not (Get-Process BakkesMod -ErrorAction SilentlyContinue)) { Say 'starting BakkesMod'; Start-Process $bm } else { Say 'BakkesMod already running' }

$startLen = if (Test-Path $log) { (Get-Item $log).Length } else { 0 }
& $py -I (Join-Path $root 'scripts\cold_start.py')
if ($LASTEXITCODE -ne 0) { Say 'cold start failed (see lines above)'; exit 1 }

Say 'waiting for the plugin (AUTO-READY in logs\ue3\plugin.log, max 300 s)'
$deadline = (Get-Date).AddSeconds(300)
while ((Get-Date) -lt $deadline) {
    if (Test-Path $log) {
        $fs = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite')
        try { $fs.Seek([Math]::Min($startLen, $fs.Length), 'Begin') | Out-Null; $new = (New-Object IO.StreamReader($fs)).ReadToEnd() } finally { $fs.Close() }
        if ($new -match 'AUTO-READY: unlocked') { Say 'READY: Competitive 1v1/2v2 unlocked and rank synced. Play > Competitive.'; exit 0 }
        if ($new -match 'AUTO-READY: gave up') { Say 'plugin gave up auto-ready; run lr_ue_init / lr_unlock / lr_rank_sync'; exit 2 }
    }
    Start-Sleep -Seconds 2
}
Say 'timeout: no AUTO-READY line. Is localrankedplugin in BakkesMod plugins.cfg and is the game in the main menu?'
exit 3
