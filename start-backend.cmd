@echo off
cd /d "%~dp0backend"
"..\.venv-local\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8001
pause
