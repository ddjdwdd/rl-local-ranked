# Copies the built LocalRankedPlugin.dll into BakkesMod's REAL data folder and makes sure plugins.cfg loads it.
# Must run OUTSIDE the Claude desktop app: that app is an MSIX package, and Windows redirects its writes under %APPDATA%
# to ...\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming (found 2026-12-08). A game started outside the app never sees
# those copies. scripts\deploy_plugin.ps1 starts this worker through explorer.exe (outside the package) and waits for it.
# Result: logs\deploy_plugin.log, last line DEPLOY-OK or DEPLOY-FAIL.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root 'logs\deploy_plugin.log'
function Say($m) { Add-Content -Path $log -Value ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m) -Encoding utf8 }
Set-Content -Path $log -Value '' -Encoding utf8
try {
    if (Get-Process RocketLeague -ErrorAction SilentlyContinue) {
        throw 'Rocket League is running: close it first (BakkesMod holds the DLL and rewrites plugins.cfg on exit)'
    }
    $bm = Join-Path $env:APPDATA 'bakkesmod\bakkesmod'
    if (-not (Test-Path (Join-Path $bm 'plugins'))) { throw "BakkesMod plugins folder not found: $bm\plugins" }
    $src = Join-Path $root 'plugin\build\Release\LocalRankedPlugin.dll'
    $dst = Join-Path $bm 'plugins\LocalRankedPlugin.dll'
    Copy-Item $src $dst -Force
    $h1 = (Get-FileHash $src).Hash; $h2 = (Get-FileHash $dst).Hash
    if ($h1 -ne $h2) { throw "hash mismatch after copy ($h1 vs $h2)" }
    Say "dll: $dst ($((Get-Item $dst).Length) bytes, sha256 $h2)"
    $cfg = Join-Path $bm 'cfg\plugins.cfg'
    $lines = if (Test-Path $cfg) { @(Get-Content $cfg) } else { @() }
    if ($lines -match '^\s*plugin load localrankedplugin\s*$') {
        Say "plugins.cfg: already loads localrankedplugin"
    } else {
        $bak = Join-Path $root ("backups\plugins.cfg.real.{0}" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
        if (Test-Path $cfg) { Copy-Item $cfg $bak; Say "plugins.cfg: backup $bak" }
        Add-Content -Path $cfg -Value 'plugin load localrankedplugin' -Encoding ascii
        Say "plugins.cfg: added 'plugin load localrankedplugin'"
    }
    Say 'DEPLOY-OK'
} catch {
    Say ("error: " + $_.Exception.Message)
    Say 'DEPLOY-FAIL'
}
