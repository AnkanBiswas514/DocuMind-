@echo off
REM DocuMind Launcher for Windows - Double-click to start everything
REM Run as Administrator if needed for port binding

@echo off
setlocal enabledelayedexpansion

set PROJECT_DIR=%~dp0
set BACKEND_DIR=%PROJECT_DIR%backend
set FRONTEND_DIR=%PROJECT_DIR%frontend

color 0A
echo ========================================
echo   🚀 Starting DocuMind (Windows)
echo ========================================
echo.

REM ========================================
REM Helper: Check if port is in use
REM ========================================
:check_port
netstat -ano | findstr ":%1" >nul
if %errorlevel% equ 0 (
    exit /b 1
) else (
    exit /b 0
)

:wait_for_service
set URL=%1
set NAME=%2
set MAX_ATTEMPTS=30
set ATTEMPT=0

echo Waiting for %NAME%...
:wait_loop
curl -s -o nul -w "%%{http_code}" %URL% >nul 2>&1
if !errorlevel! equ 0 (
    echo [OK] %NAME% is ready
    exit /b 0
)
timeout /t 1 /nobreak >nul
set /a ATTEMPT+=1
if !ATTEMPT! LSS %MAX_ATTEMPTS% goto wait_loop
echo [ERROR] %NAME% timeout
exit /b 1

REM ========================================
REM Check/Start Ollama
REM ========================================
call :check_port 11434
if %errorlevel% equ 1 (
    echo [INFO] Ollama already running on port 11434
) else (
    echo Starting Ollama...
    start /b ollama serve >nul 2>&1
    timeout /t 3 /nobreak >nul
)

REM Check if model exists
ollama list | findstr "llama3.1:8b" >nul
if %errorlevel% neq 0 (
    echo Pulling llama3.1:8b model (first run only)...
    ollama pull llama3.1:8b
)

REM ========================================
REM Start Backend
REM ========================================
echo.
echo ========================================
echo Starting Backend...
echo ========================================
cd /d "%BACKEND_DIR%"

if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)

call venv\Scripts\activate.bat

echo Installing dependencies...
pip install -q -r requirements.txt

if not exist .env (
    copy .env.example .env
    echo.
    echo ========================================
    echo IMPORTANT: Edit backend\.env with your LLM settings!
    echo ========================================
)

echo Starting backend server...
start "DocuMind Backend" cmd /k "cd /d "%BACKEND_DIR%" && call venv\Scripts\activate.bat && uvicorn app.main:app --reload"

REM Wait for backend
call :wait_for_service "http://localhost:8000/api/health" "Backend"

REM ========================================
REM Start Frontend
REM ========================================
echo.
echo ========================================
echo Starting Frontend...
echo ========================================
cd /d "%FRONTEND_DIR%"

if not exist node_modules (
    echo Installing npm dependencies...
    npm install --prefer-offline
)

echo Starting frontend dev server...
start "DocuMind Frontend" cmd /k "cd /d "%FRONTEND_DIR%" && npm run dev"

call :wait_for_service "http://localhost:5173" "Frontend"

REM ========================================
REM Open Browser
REM ========================================
echo.
echo ========================================
echo DocuMind is ready!
echo ========================================
echo.
echo Frontend: http://localhost:5173
echo Backend API: http://localhost:8000/docs
echo.
start http://localhost:5173

echo.
echo Press Ctrl+C in the backend/frontend windows to stop.
echo This window will stay open to show logs.
echo.

REM Keep window open
pause
goto :eof