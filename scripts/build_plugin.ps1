# Builds plugin/ (x64 Release) with MSVC + CMake on D: and deploys the DLL into BakkesMod's plugins folder.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_plugin.ps1 [-NoDeploy]
param([switch]$NoDeploy)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$env:TEMP = 'D:\ranked mode\tmp'; $env:TMP = 'D:\ranked mode\tmp'
$cmake = (Get-Command cmake -ErrorAction Stop).Source
$build = Join-Path $root 'plugin\build'
& $cmake -S "$root\plugin" -B $build -G "Visual Studio 17 2022" -A x64 "-DCMAKE_INSTALL_PREFIX=$build\install"
if ($LASTEXITCODE) { throw "cmake configure failed" }
& $cmake --build $build --config Release
if ($LASTEXITCODE) { throw "cmake build failed" }
$dll = Join-Path $build 'Release\LocalRankedPlugin.dll'
if (-not (Test-Path $dll)) { throw "dll not found: $dll" }
Write-Host "built: $dll ($((Get-Item $dll).Length) bytes)"
if (-not $NoDeploy) {
    # not a plain Copy-Item: from inside the Claude desktop app that lands in its redirected AppData copy (see deploy_plugin_worker.ps1)
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'deploy_plugin.ps1')
    if ($LASTEXITCODE) { throw "deploy failed (logs\deploy_plugin.log)" }
}
