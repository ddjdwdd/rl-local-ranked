@echo off
rem RL Local Ranked launcher (console stays open for errors). No-console version: Launch_RL_Local_Ranked.vbs
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" "%~dp0launcher\app.py" %*
if errorlevel 1 pause
