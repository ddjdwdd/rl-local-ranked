# Hot reload of LocalRankedPlugin while Rocket League keeps running (user rule 2026-12-08: never restart the game).
# BakkesMod rcon: plugin unload -> copy the built DLL into the REAL %APPDATA%\bakkesmod plugins folder -> plugin load.
# Must run OUTSIDE the Claude desktop app (MSIX file redirection, see deploy_plugin_worker.ps1): bm_rcon.py reads the rcon
# password from %APPDATA%\bakkesmod\bakkesmod\cfg\config.cfg, which inside the app is the app's private copy (authno).
# Started by scripts\hot_reload_plugin.ps1 through explorer.exe. Result: logs\hot_reload.log, last line RELOAD-OK / RELOAD-FAIL.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root 'logs\hot_reload.log'
$py = Join-Path $root '.venv\Scripts\python.exe'
$rcon = Join-Path $root 'scripts\bm_rcon.py'
function Say($m) { Add-Content -Path $log -Value ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m) -Encoding utf8 }
function Rcon($cmd) { $out = & $py $rcon $cmd 2>&1 | Out-String; Say ("rcon: " + ($out -replace "\s+", ' ').Trim()); if ($out -notmatch 'auth:\s*authyes') { throw "rcon auth failed" } }
Set-Content -Path $log -Value '' -Encoding utf8
try {
    if (-not (Get-Process RocketLeague -ErrorAction SilentlyContinue)) { throw 'Rocket League is not running (use deploy_plugin.ps1 instead)' }
    $src = Join-Path $root 'plugin\build\Release\LocalRankedPlugin.dll'
    $dst = Join-Path $env:APPDATA 'bakkesmod\bakkesmod\plugins\LocalRankedPlugin.dll'
    Rcon 'plugin unload localrankedplugin'
    $ok = $false
    for ($i = 0; $i -lt 20 -and -not $ok; $i++) {
        Start-Sleep -Milliseconds 500
        try { Copy-Item $src $dst -Force; $ok = $true } catch { }
    }
    if (-not $ok) { Rcon 'plugin load localrankedplugin'; throw 'DLL still locked after unload (old DLL re-loaded)' }
    $h1 = (Get-FileHash $src).Hash; $h2 = (Get-FileHash $dst).Hash
    if ($h1 -ne $h2) { throw "hash mismatch after copy ($h1 vs $h2)" }
    Say "dll: $dst ($((Get-Item $dst).Length) bytes, sha256 $h2)"
    Rcon 'plugin load localrankedplugin'
    Say 'RELOAD-OK'
} catch {
    Say ("error: " + $_.Exception.Message)
    Say 'RELOAD-FAIL'
}
