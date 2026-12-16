@echo off
setlocal enabledelayedexpansion
title Agricultural Intelligence Platform — Exhibition Launcher

echo =====================================================================
echo   AGRICULTURAL INTELLIGENCE PLATFORM — EXHIBITION RUNNER
echo =====================================================================
echo.

:: 1. Locate project directories
set "APP_DIR="
if exist "%~dp0backend\src\greenhouse\main.py" (
    set "APP_DIR=%~dp0"
) else if exist "%~dp0app\smart-greenhouse-iot-dashboard-main\backend\src\greenhouse\main.py" (
    set "APP_DIR=%~dp0app\smart-greenhouse-iot-dashboard-main\"
)

if "%APP_DIR%"=="" (
    echo [ERROR] Could not locate Agricultural Intelligence Platform!
    echo Expected backend/src/greenhouse/main.py in:
    echo   - %~dp0
    echo   - %~dp0app\smart-greenhouse-iot-dashboard-main\
    echo.
    echo Please make sure START_EXHIBITION.bat is placed in the project directory.
    pause
    exit /b 1
)

set "BACKEND_DIR=%APP_DIR%backend"
set "FRONTEND_DIR=%APP_DIR%frontend"
set "SCRIPTS_DIR=%APP_DIR%scripts"

:: 2. Check System Prerequisites
echo [*] Checking system prerequisites...

where python >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Python is not installed or not in system PATH!
    echo Please install Python 3.10+ from https://python.org and ensure "Add Python to PATH" is checked.
    echo.
    pause
    exit /b 1
)

where node >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Node.js is not installed or not in system PATH!
    echo Please install Node.js from https://nodejs.org
    echo.
    pause
    exit /b 1
)

where npm >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] npm is not installed or not in system PATH!
    echo.
    pause
    exit /b 1
)

:: 3. Verify Python dependencies
python -c "import fastapi, uvicorn, sqlalchemy, pydantic" >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo.
    echo [WARNING] Missing Python backend dependencies. Attempting automatic install...
    pip install -e "%BACKEND_DIR%"
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Failed to install backend dependencies! Please run:
        echo   pip install -r "%BACKEND_DIR%\requirements.txt"
        pause
        exit /b 1
    )
)

:: 4. Verify Frontend node_modules
if not exist "%FRONTEND_DIR%\node_modules" (
    echo.
    echo [WARNING] Frontend node_modules missing. Running npm install...
    pushd "%FRONTEND_DIR%"
    call npm install
    popd
    if not exist "%FRONTEND_DIR%\node_modules" (
        echo [ERROR] Failed to install frontend packages! Please run:
        echo   cd "%FRONTEND_DIR%" ^&^& npm install
        pause
        exit /b 1
    )
)

echo [OK] All system prerequisites verified.
echo.

:: 5. Detect Laptop Local LAN IP for ESP32 Configuration
set "LAPTOP_IP=127.0.0.1"
for /f "tokens=*" %%i in ('python -c "import socket; ips = [ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith('127.')]; print(ips[0] if ips else '127.0.0.1')"' ) do (
    set "LAPTOP_IP=%%i"
)

:: 6. Launch Backend (Avoid Duplicate if already running)
set "BACKEND_NEED_WAIT=0"
python "%SCRIPTS_DIR%\wait_for_service.py" http://127.0.0.1:8000/health 0.5 >nul 2>nul
if %ERRORLEVEL% equ 0 (
    echo [INFO] Backend is already running on http://127.0.0.1:8000
) else (
    echo [STARTING] Launching FastAPI backend in a separate terminal...
    start "Agricultural Intelligence Platform - Backend (Port 8000)" cmd /k "cd /d "%BACKEND_DIR%" && title Agricultural Intelligence - Backend (Port 8000) && python -m uvicorn greenhouse.main:create_app --factory --host 0.0.0.0 --port 8000"
    set "BACKEND_NEED_WAIT=1"
)

:: 7. Launch Frontend (Avoid Duplicate if already running)
set "FRONTEND_NEED_WAIT=0"
python "%SCRIPTS_DIR%\wait_for_service.py" http://localhost:5173 0.5 >nul 2>nul
if %ERRORLEVEL% equ 0 (
    echo [INFO] Frontend is already running on http://localhost:5173
) else (
    echo [STARTING] Launching Vite frontend in a separate terminal...
    start "Agricultural Intelligence Platform - Frontend (Port 5173)" cmd /k "cd /d "%FRONTEND_DIR%" && title Agricultural Intelligence - Frontend (Port 5173) && npm run dev"
    set "FRONTEND_NEED_WAIT=1"
)

:: 8. Dynamic wait without fixed delays
if "!BACKEND_NEED_WAIT!"=="1" (
    echo [*] Waiting for backend to initialize...
    python "%SCRIPTS_DIR%\wait_for_service.py" http://127.0.0.1:8000/health 15 >nul 2>nul
    if %ERRORLEVEL% neq 0 (
        echo [WARNING] Backend did not respond within 15 seconds. Please inspect the Backend terminal window for error details.
    ) else (
        echo [OK] Backend is healthy and ready.
    )
)

if "!FRONTEND_NEED_WAIT!"=="1" (
    echo [*] Waiting for frontend to initialize...
    python "%SCRIPTS_DIR%\wait_for_service.py" http://localhost:5173 15 >nul 2>nul
    if %ERRORLEVEL% neq 0 (
        echo [WARNING] Frontend did not respond within 15 seconds. Please inspect the Frontend terminal window for error details.
    ) else (
        echo [OK] Frontend is ready.
    )
)

:: 9. Open Browser
echo [*] Opening dashboard in your default browser...
start "" http://localhost:5173

:: 10. Display Exhibition Quick Reference Guide
echo.
echo =====================================================================
echo                  EXHIBITION DEMO IS RUNNING!
echo =====================================================================
echo   Local Dashboard:   http://localhost:5173
echo   Local API Docs:    http://localhost:8000/docs
echo   Network Endpoint:  http://!LAPTOP_IP!:8000/api/readings
echo.
echo   Demo Login Credentials:
echo     - Operator: operator / operator123
echo     - Viewer:   viewer   / viewer123
echo.
echo   ESP32 USB Serial Telemetry:
echo     1. Connect your ESP32 DevKit V1 to this laptop using micro-USB.
echo     2. The backend automatically opens COM9 @ 115200 baud (or port set in .env).
echo     3. Live sensor telemetry streams directly into the dashboard!
echo     4. IMPORTANT: Ensure Arduino IDE Serial Monitor is CLOSED so the backend
echo        can claim exclusive access to the USB COM port.
echo.
echo  -------------------------------------------------------------------
echo  Keep the Backend and Frontend terminal windows open during demo.
echo  Press any key to close this launcher window (services keep running).
echo =====================================================================
pause >nul
