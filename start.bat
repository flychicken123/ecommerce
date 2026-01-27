@echo off
setlocal

title Taobao Smart Search

echo ========================================
echo   Taobao Smart Search - Starting...
echo ========================================
echo.

cd /d "%~dp0"

REM Check Python
where python >nul 2>&1
if errorlevel 1 (
    echo [INFO] Python not found. Attempting to install via winget...
    echo.
    where winget >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] winget is not available. Please install Python manually:
        echo https://www.python.org/downloads/
        echo Make sure to check "Add Python to PATH" during installation.
        pause
        exit /b 1
    )
    winget install Python.Python.3.12 --accept-source-agreements --accept-package-agreements
    if errorlevel 1 (
        echo [ERROR] Failed to install Python. Please install manually:
        echo https://www.python.org/downloads/
        pause
        exit /b 1
    )
    echo.
    echo [SUCCESS] Python installed. Please restart this script for PATH to take effect.
    pause
    exit /b 0
)

REM Check virtual environment
if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found
    echo Please run install.bat first
    pause
    exit /b 1
)

REM Check .env file
if not exist ".env" (
    echo [ERROR] .env configuration file not found
    if exist ".env.example" (
        echo Creating from template...
        copy ".env.example" ".env" >nul
        echo [IMPORTANT] Please edit .env file and add your Deepseek API Key
        notepad ".env"
    )
    pause
    exit /b 1
)

echo Starting server...
echo Access: http://localhost:8000
echo Press Ctrl+C to stop
echo.

REM Run with venv python
"venv\Scripts\python.exe" -m app.main

pause
