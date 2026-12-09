@echo off
setlocal
title SENTINEL AI - Starter

REM Run this file from the project root. The backend and frontend open
REM in separate terminal windows and keep running until those windows close.

set "ROOT=%~dp0"

echo.
echo ==========================================
echo       SENTINEL AI - Starting App
echo ==========================================
echo.

if not exist "%ROOT%backend\app\main.py" (
    echo [ERROR] Backend entry point not found:
    echo         "%ROOT%backend\app\main.py"
    echo Make sure starter.bat is in the project root.
    pause
    exit /b 1
)

if not exist "%ROOT%frontend\package.json" (
    echo [ERROR] Frontend package.json not found:
    echo         "%ROOT%frontend\package.json"
    echo Make sure starter.bat is in the project root.
    pause
    exit /b 1
)

where uv >nul 2>nul
if errorlevel 1 (
    echo [ERROR] 'uv' was not found in PATH.
    echo Install uv or add it to PATH, then try again.
    pause
    exit /b 1
)

echo [1/2] Starting FastAPI backend...
start "SENTINEL AI - Backend" cmd /k "cd /d ""%ROOT%"" && uv run uvicorn app.main:app --app-dir backend --port 8000"

echo [2/2] Starting React frontend...
start "SENTINEL AI - Frontend" cmd /k "cd /d ""%ROOT%frontend"" && npm.cmd run dev"

echo.
echo Backend:  http://localhost:8000
echo API docs: http://localhost:8000/docs
echo Frontend: http://localhost:5173
echo.
echo Both services are running in separate terminal windows.
echo Close those terminal windows to stop the services.
echo.
pause
endlocal
