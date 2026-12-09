@echo off
setlocal
title SENTINEL AI - Starter

REM Place this file in the SENTINEL AI project root.
REM Starts MediaMTX, FastAPI, and React frontend in separate windows.

set "ROOT=%~dp0"
set "MEDIAMTX_EXE=C:\mediamtx\mediamtx.exe"

echo.
echo ==========================================
echo       SENTINEL AI - Starting App
echo ==========================================
echo.

if not exist "%ROOT%backend\app\main.py" (
    echo [ERROR] Backend entry point not found:
    echo         "%ROOT%backend\app\main.py"
    echo Place this BAT file in the project root.
    pause
    exit /b 1
)

if not exist "%ROOT%frontend\package.json" (
    echo [ERROR] Frontend package.json not found:
    echo         "%ROOT%frontend\package.json"
    echo Place this BAT file in the project root.
    pause
    exit /b 1
)

where uv >nul 2>nul
if errorlevel 1 (
    echo [ERROR] 'uv' was not found in PATH.
    pause
    exit /b 1
)

where npm.cmd >nul 2>nul
if errorlevel 1 (
    echo [ERROR] npm was not found in PATH.
    echo Install Node.js or add it to PATH.
    pause
    exit /b 1
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo [WARNING] FFmpeg was not found in PATH.
    echo Video simulation may not work until FFmpeg is installed.
) else (
    echo [OK] FFmpeg detected.
)

if not exist "%MEDIAMTX_EXE%" (
    echo [WARNING] MediaMTX not found:
    echo           "%MEDIAMTX_EXE%"
    echo Extract MediaMTX into C:\mediamtx or edit MEDIAMTX_EXE in this file.
    echo Backend and frontend will still start.
) else (
    echo [1/3] Starting MediaMTX RTSP server...
    start "SENTINEL AI - MediaMTX" cmd /k "cd /d ""C:\mediamtx"" && ""%MEDIAMTX_EXE%"""
    timeout /t 2 /nobreak >nul
)

echo [2/3] Starting FastAPI backend...
start "SENTINEL AI - Backend" cmd /k "cd /d ""%ROOT%"" && uv run uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000"

echo [3/3] Starting React frontend...
start "SENTINEL AI - Frontend" cmd /k "cd /d ""%ROOT%frontend"" && npm.cmd run dev"

echo.
echo ==========================================
echo Frontend:       http://localhost:5173
echo Backend:        http://localhost:8000
echo API docs:       http://localhost:8000/docs
echo MediaMTX RTSP:  rtsp://localhost:8554
echo ==========================================
echo Keep the service terminal windows open.
echo Close each terminal window to stop its service.
echo.
pause
endlocal
