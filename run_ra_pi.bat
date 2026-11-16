@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title RA Pi - Regulatory & Pharma Intelligence Launcher

echo ========================================================================
echo   RA pi - Regulatory ^& Pharma Intelligence Platform
echo ========================================================================
echo.

REM 1. Ensure Python virtual environment exists
if not exist "venv\Scripts\python.exe" (
    echo [1/4] Creating Python virtual environment...
    where python >nul 2>&1
    if errorlevel 1 (
        echo ERROR: Python was not found in PATH. Please install Python 3.10+ first.
        pause
        exit /b 1
    )
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [1/4] Installing Python dependencies...
    "venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install Python requirements.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Python environment ready.
)

REM 2. Ensure Node dependencies & Next.js production build exist
where npm >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js / npm was not found in PATH. Please install Node.js LTS first.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo [2/4] Installing frontend packages...
    pushd frontend
    call npm install
    if errorlevel 1 (
        popd
        echo ERROR: npm install failed.
        pause
        exit /b 1
    )
    popd
)

if not exist "frontend\.next\BUILD_ID" (
    echo [2/4] Building frontend application...
    pushd frontend
    call npm run build
    if errorlevel 1 (
        popd
        echo ERROR: Frontend build failed.
        pause
        exit /b 1
    )
    popd
) else (
    echo [2/4] Frontend build ready.
)

REM 3. Stop any stale RA pi processes previously using ports 8000 or 3000
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000,3000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1

echo [3/4] Starting backend API server (port 8000)...
start "RA Pi Backend" /min cmd /c ""%~dp0venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"

echo [3/4] Starting web portal server (port 3000)...
start "RA Pi Frontend" /min cmd /c "cd /d "%~dp0frontend" && npm run start -- -p 3000"

echo [4/4] Waiting for services to initialize...
powershell -NoProfile -Command "$deadline = (Get-Date).AddSeconds(35); while ((Get-Date) -lt $deadline) { try { $b = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/api/shell/bootstrap' -TimeoutSec 2; $f = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000' -TimeoutSec 2; if ($b.StatusCode -eq 200 -and $f.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Milliseconds 600 }; exit 1"
if errorlevel 1 (
    echo.
    echo WARNING: Services took longer than expected to respond. Check the minimized server windows if http://localhost:3000 does not load.
) else (
    echo.
    echo Opening RA pi in your default browser: http://localhost:3000
    start "" "http://localhost:3000"
)

echo.
echo ========================================================================
echo   RA pi is running at http://localhost:3000
echo   Keep this window open while using the application.
echo   Press any key in THIS window to stop RA pi servers and exit...
echo ========================================================================
pause >nul

echo Stopping RA pi services...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000,3000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1
echo Stopped.
exit /b 0
