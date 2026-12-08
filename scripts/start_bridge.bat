@echo off
cd /d "D:\ranked mode\rl-local-ranked"
echo Gemini-Claude bridge on http://127.0.0.1:8765  (log: logs\bridge.log, Ctrl+C stops)
".venv\Scripts\python.exe" "scripts\gemini_claude_bridge.py"
pause
