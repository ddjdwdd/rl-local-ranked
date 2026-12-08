@echo off
rem RL Local Ranked - uninstall: removes the plugin DLL, its plugins.cfg line and the desktop shortcut.
rem Your rank data (data\) is kept. Add --purge-data to delete it too (a zip backup goes to backups\ first).
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0installer\setup.py" --uninstall %*
) else (
  where py >nul 2>nul && (py -3 "%~dp0installer\setup.py" --uninstall %*) || (python "%~dp0installer\setup.py" --uninstall %*)
)
pause
