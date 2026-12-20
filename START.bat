@echo off
cd /d C:\AI_Workspace\ai_workspace_core
echo Starting AI Workspace OS...
echo.
taskkill /F /IM python.exe 2>nul
timeout /t 2 /nobreak >nul
uvicorn main:app --host 0.0.0.0 --port 8000 --reload --reload-dir core --reload-dir ui
pause
