@echo off
REM Super Trader Engine - Auto-Restart Launcher
REM Runs with automatic restart on crash, logging all activity

setlocal enabledelayedexpansion

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%.."
set LOG_FILE=%CD%\logs\engine_start.log
set MAX_RESTARTS=1000
set RESTART_COUNT=0

echo. >> "%LOG_FILE%"
echo ================================================================================ >> "%LOG_FILE%"
echo Starting Super Trader Engine - %date% %time% >> "%LOG_FILE%"
echo ================================================================================ >> "%LOG_FILE%"

:restart_loop
set /a RESTART_COUNT+=1

if %RESTART_COUNT% gtr %MAX_RESTARTS% (
    echo. >> "%LOG_FILE%"
    echo Max restarts %MAX_RESTARTS% reached. Stopping. >> "%LOG_FILE%"
    echo. >> "%LOG_FILE%"
    exit /b 1
)

echo. >> "%LOG_FILE%"
echo [%time%] Starting engine - Attempt %RESTART_COUNT%/%MAX_RESTARTS% >> "%LOG_FILE%"

REM Service startet die Engine selbst endlos neu (Backoff + Alarme).
python engine/core/engine_service.py >> "%LOG_FILE%" 2>&1
set EXITCODE=!errorlevel!

REM Exit-Code 3 = Engine laeuft schon in einer anderen Instanz -> nicht nochmal starten
if "!EXITCODE!"=="3" (
    echo [%time%] Engine laeuft bereits - Launcher beendet sich. >> "%LOG_FILE%"
    exit /b 0
)

echo [%time%] Service exited with code !EXITCODE!. Restarting in 10 seconds... >> "%LOG_FILE%"
timeout /t 10 /nobreak >nul

goto restart_loop
