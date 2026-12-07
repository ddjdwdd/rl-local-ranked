@echo off
cd /d "%~dp0.."
set "TEMP=D:\ranked mode\tmp"
set "TMP=D:\ranked mode\tmp"
".venv\Scripts\python.exe" -u scripts\sim_run_all.py --background
