@echo off
setlocal enabledelayedexpansion

title Taobao Smart Search - Install

echo ========================================
echo   Taobao Smart Search - Installation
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

echo [1/4] Python detected:
python --version
echo.

REM Create virtual environment
echo [2/4] Creating virtual environment...
if exist "venv\Scripts\python.exe" (
    echo Virtual environment already exists, skipping...
) else (
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment
        pause
        exit /b 1
    )
    echo Virtual environment created successfully
)
echo.

REM Install dependencies
echo [3/4] Installing dependencies...
call "venv\Scripts\pip.exe" install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies
    pause
    exit /b 1
)
echo.

REM Check .env file
echo [4/4] Checking configuration...
if not exist ".env" (
    if exist ".env.example" (
        echo .env not found, creating from template...
        copy ".env.example" ".env" >nul
        echo.
        echo [IMPORTANT] Please edit .env file and add your Deepseek API Key
        echo File location: %cd%\.env
        echo.
    ) else (
        echo [WARNING] Neither .env nor .env.example found
    )
) else (
    echo .env configuration file exists
)

echo.
echo ========================================
echo   Installation Complete!
echo ========================================
echo.
echo To start: double-click start.bat
echo Access: http://localhost:8000
echo.
pause
