# Queue BakkesMod console commands for LocalRankedPlugin (it polls data/lr_cmd.txt every 0.5 s).  Usage: lr_cmd.ps1 "lr_ping" "lr_unhook_all"
param([Parameter(ValueFromRemainingArguments)][string[]]$Cmds)
$f = Join-Path (Split-Path -Parent $PSScriptRoot) 'data\lr_cmd.txt'
Add-Content -Path $f -Value $Cmds -Encoding ascii
