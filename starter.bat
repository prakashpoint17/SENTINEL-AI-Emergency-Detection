@echo off
setlocal enabledelayedexpansion
title SENTINEL AI - Starter

set "ROOT=%~dp0"
cd /d "%ROOT%"

echo.
echo ========================================================
echo           SENTINEL AI - Command Center Starter
echo ========================================================
echo.

REM Ensure Docker Desktop CLI is discoverable even in fresh Explorer sessions
if exist "%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin\docker.exe" (
    set "PATH=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin;%PATH%"
)
if exist "C:\Program Files\Docker\Docker\resources\bin\docker.exe" (
    set "PATH=C:\Program Files\Docker\Docker\resources\bin;%PATH%"
)

where docker >nul 2>nul
if errorlevel 1 goto :local_mode

docker info >nul 2>nul
if errorlevel 1 (
    echo [INFO] Docker CLI found, waiting for Docker Desktop engine...
    if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" (
        start "" "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
    )
    timeout /t 8 /nobreak >nul
    docker info >nul 2>nul
    if errorlevel 1 (
        echo [WARNING] Docker Desktop is not running. Falling back to local mode.
        goto :local_mode
    )
)

echo [1/3] Starting Docker Compose stack (postgres, redis, mediamtx, mailpit, backend, frontend)...
docker compose up -d
if errorlevel 1 (
    echo [ERROR] docker compose up failed. Check Docker Desktop logs.
    pause
    exit /b 1
)

echo [2/3] Waiting for backend health check...
set /a TRIES=0
:wait_docker
set /a TRIES+=1
curl -fsS http://localhost:5173/health >nul 2>nul
if not errorlevel 1 goto :docker_ready
if %TRIES% GEQ 30 (
    echo [WARNING] Health check timed out; opening dashboard anyway.
    goto :docker_ready
)
timeout /t 2 /nobreak >nul
goto :wait_docker

:docker_ready
echo [3/3] Opening SENTINEL AI in your browser...
start "" "http://localhost:5173"
echo.
echo ========================================================
echo   SENTINEL AI (Docker Stack) is RUNNING
echo   Dashboard:      http://localhost:5173
echo   API Docs:       http://localhost:8000/docs
echo   Mailpit (SMTP): http://localhost:8025
echo   MediaMTX RTSP:  rtsp://localhost:8554
echo ========================================================
echo   To view logs:  docker compose logs -f
echo   To stop all:   docker compose down
echo ========================================================
echo.
pause
exit /b 0

:local_mode
echo [INFO] Starting local Windows services...
set "MEDIAMTX_EXE=C:\mediamtx\mediamtx.exe"
set "PY_EXE=%ROOT%.venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

if exist "%MEDIAMTX_EXE%" (
    echo [1/3] Starting MediaMTX RTSP server...
    start "SENTINEL AI - MediaMTX" cmd /k "cd /d C:\mediamtx && "%MEDIAMTX_EXE%""
    timeout /t 2 /nobreak >nul
) else (
    echo [WARNING] MediaMTX not found at %MEDIAMTX_EXE%
)

echo [2/3] Starting FastAPI backend on port 8000...
start "SENTINEL AI - Backend" cmd /k "cd /d "%ROOT%" && "%PY_EXE%" -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000"

echo [3/3] Starting React frontend on port 5173...
start "SENTINEL AI - Frontend" cmd /k "cd /d "%ROOT%frontend" && npm.cmd run dev"

timeout /t 4 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo ========================================================
echo   SENTINEL AI (Local Mode) is STARTING
echo   Dashboard:      http://localhost:5173
echo   API Docs:       http://localhost:8000/docs
echo   MediaMTX RTSP:  rtsp://localhost:8554
echo ========================================================
echo   Close the opened terminal windows to stop the services.
echo.
pause
endlocal