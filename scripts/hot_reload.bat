@echo off
rem Started by scripts\hot_reload_plugin.ps1 through explorer.exe so it runs outside the Claude app package.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0hot_reload_worker.ps1"
