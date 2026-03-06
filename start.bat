@echo off
title Jarvis AI Assistant
color 0A

echo ============================================
echo   JARVIS AI Assistant - Starting...
echo ============================================
echo.

:: Kill any existing Jarvis instances to avoid Telegram conflicts
taskkill /F /IM python.exe /FI "WINDOWTITLE eq Jarvis*" >nul 2>&1
wmic process where "CommandLine like '%%main.py%%'" delete >nul 2>&1
timeout /t 2 /nobreak >nul

:: Check if Ollama is running
curl -s http://localhost:11434/api/tags >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Starting Ollama server...
    start /B "" "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" serve
    timeout /t 4 /nobreak >nul
)

echo [OK] Ollama is running
echo [OK] Launching Jarvis GUI... kelgin plota gey
echo.

:: Activate venv and run
call .venv\Scripts\activate.bat
python main.py

pause
