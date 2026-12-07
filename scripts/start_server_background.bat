@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" -c "import sys; sys.path.insert(0,'scripts'); import cold_start; cold_start.start_server_detached()" > logs\start_server.log 2>&1
