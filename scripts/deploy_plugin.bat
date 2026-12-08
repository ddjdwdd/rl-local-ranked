@echo off
rem Started by scripts\deploy_plugin.ps1 through explorer.exe so it runs outside the Claude app package (see deploy_plugin_worker.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy_plugin_worker.ps1"
