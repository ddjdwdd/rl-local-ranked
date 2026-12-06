# Phase 0: local environment discovery. Read-only. Writes JSON to runtime/env_discovery.json
$ErrorActionPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
$drives = (Get-PSDrive -PSProvider FileSystem).Root
$res = [ordered]@{}

function Find-Files($names, $dirs, $depth) {
    foreach ($d in $dirs) {
        if (Test-Path $d) {
            Get-ChildItem -Path $d -Recurse -Depth $depth -File -Include $names -ErrorAction SilentlyContinue |
                Select-Object -ExpandProperty FullName
        }
    }
}

# Rocket League
$rlRoots = @()
foreach ($d in $drives) {
    $rlRoots += @("${d}Program Files\Epic Games", "${d}Program Files (x86)\Steam\steamapps\common", "${d}SteamLibrary\steamapps\common", "${d}Games", "${d}Epic Games", "${d}Steam")
}
$rlRoots += "$env:USERPROFILE\Desktop","$env:USERPROFILE\Downloads","D:\ranked mode"
$res.RocketLeagueExe = @(Find-Files @('RocketLeague.exe') ($rlRoots | Select-Object -Unique) 6)
$res.EACFiles = @($res.RocketLeagueExe | ForEach-Object { Get-ChildItem (Split-Path $_) -Filter '*EasyAntiCheat*' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name })

# BakkesMod
$bm = @("$env:APPDATA\bakkesmod","$env:ProgramFiles\BakkesMod","${env:ProgramFiles(x86)}\BakkesMod","$env:LOCALAPPDATA\BakkesMod")
$res.BakkesModDirs = @($bm | Where-Object { Test-Path $_ })
$res.BakkesModExe = @(Find-Files @('BakkesMod.exe') ($bm + "$env:USERPROFILE\Downloads") 4)
$res.BakkesModSDK = @(Find-Files @('bakkesmod.h','pluginsdk.lib','bakkesmodsdk.lib') ($bm + "$env:USERPROFILE\Documents","$env:USERPROFILE\source","D:\ranked mode") 6)

# Build tools
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$res.vswhere = if (Test-Path $vswhere) { & $vswhere -all -products * -format json | ConvertFrom-Json | Select-Object displayName,installationPath,installationVersion } else { 'not found' }
foreach ($t in 'cl','msbuild','cmake','ninja','git','python','py','pip','cargo','rustc','node') {
    $c = Get-Command $t -ErrorAction SilentlyContinue
    $res["tool_$t"] = if ($c) { $c.Source } else { 'NOT FOUND' }
}

# Python
$res.PyLauncher = @(& py -0p 2>&1)
$res.PythonExes = @(Find-Files @('python.exe') @("$env:LOCALAPPDATA\Programs\Python","C:\Python*","$env:ProgramFiles\Python*") 2)
$res.Venvs = @()
foreach ($d in @('D:\ranked mode',"$env:USERPROFILE")) {
    $res.Venvs += @(Get-ChildItem $d -Recurse -Depth 4 -Filter pyvenv.cfg -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
}
$res.PipRLPackages = @(& python -m pip list 2>$null | Select-String -Pattern 'rlbot|rlgym|torch|onnx|numpy|flatbuffers|pytest|rlutilities')
$res.GPU = @(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name)
$res.CPU = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)

# RLBot
$rlbotDirs = @("$env:LOCALAPPDATA\RLBotGUIX","$env:APPDATA\RLBotGUIX","$env:LOCALAPPDATA\RLBot","$env:USERPROFILE\Documents\RLBot","D:\ranked mode","$env:USERPROFILE\Downloads","$env:USERPROFILE\Desktop")
$res.RLBotServer = @(Find-Files @('RLBotServer*.exe','RLBotServer*') $rlbotDirs 6)
$res.RLBotGUI = @(Find-Files @('RLBotGUI*.exe','rlbot-gui*') $rlbotDirs 5)
$res.BotConfigs = @(Get-ChildItem 'D:\ranked mode' -Recurse -Depth 8 -Include '*.cfg','bot.toml','*.bot.toml' -File -ErrorAction SilentlyContinue | Select-Object -First 100 -ExpandProperty FullName)
$res.WeightFiles = @(Get-ChildItem 'D:\ranked mode' -Recurse -Depth 10 -Include '*.pt','*.pth','*.onnx','*.safetensors','*.ckpt' -File -ErrorAction SilentlyContinue | Select-Object -First 200 | ForEach-Object { "$($_.FullName)  [$([math]::Round($_.Length/1MB,2)) MB]" })
$res.RLBotDirsTop = @(Get-ChildItem 'D:\ranked mode\RLBot' -Force -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)
$res.RLBotPipPkgs = @(Get-ChildItem "$env:LOCALAPPDATA\RLBotGUIX" -Directory -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)

New-Item -ItemType Directory -Force "$root\runtime" | Out-Null
$res | ConvertTo-Json -Depth 5 | Set-Content "$root\runtime\env_discovery.json" -Encoding utf8
$res | ConvertTo-Json -Depth 5
