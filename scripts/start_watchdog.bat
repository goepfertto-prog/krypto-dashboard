@echo off
REM Super Trader Engine - Watchdog Service Launcher
REM Runs the watchdog with auto-restart on crash

setlocal enabledelayedexpansion

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%.."
set LOG_FILE=%CD%\logs\watchdog_start.log
set MAX_RESTARTS=100
set RESTART_COUNT=0

echo. >> "%LOG_FILE%"
echo ================================================================================ >> "%LOG_FILE%"
echo Starting Super Trader Engine Watchdog - %date% %time% >> "%LOG_FILE%"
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
echo [%time%] Starting watchdog - Attempt %RESTART_COUNT%/%MAX_RESTARTS% >> "%LOG_FILE%"

REM Run watchdog (checks engine every minute)
python -u engine/core/watchdog.py --interval 60 >> "%LOG_FILE%" 2>&1
if "!errorlevel!"=="3" exit /b 0

REM If we get here, watchdog crashed
echo [%time%] Watchdog exited with code !errorlevel!. Restarting in 30 seconds... >> "%LOG_FILE%"
timeout /t 30 /nobreak

goto restart_loop
