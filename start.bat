@echo off
setlocal

title Taobao Smart Search

echo ========================================
echo   Taobao Smart Search - Starting...
echo ========================================
echo.

cd /d "%~dp0"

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
