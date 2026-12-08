@echo off
rem RL Local Ranked - full setup (safe to run again). Log: logs\install.log
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0installer\setup.py" %*
) else (
  where py >nul 2>nul && (py -3 "%~dp0installer\setup.py" %*) || (python "%~dp0installer\setup.py" %*)
)
pause
