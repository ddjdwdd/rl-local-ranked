@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" -u scripts\live_log.py
pause
