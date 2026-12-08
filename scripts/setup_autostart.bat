@echo off
REM Setup Super Trader Engine to auto-start with Windows
REM Run this as Administrator

echo.
echo ===============================================================================
echo Setting up Super Trader Engine for Windows Auto-Start
echo ===============================================================================
echo.

REM Check for admin privileges
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: This script must be run as Administrator
    echo.
    echo Please right-click this file and select "Run as administrator"
    pause
    exit /b 1
)

set PROJECT_DIR=%~dp0
set TASK_NAME=SuperTraderEngine
set BATCH_FILE=%PROJECT_DIR%start_engine.bat

echo Project directory: %PROJECT_DIR%
echo Batch file: %BATCH_FILE%
echo Task name: %TASK_NAME%
echo.

REM Delete existing task if it exists
echo Removing existing task (if any)...
taskkill /tn "%TASK_NAME%" /f 2>nul
schtasks /delete /tn "%TASK_NAME%" /f 2>nul

echo.
echo Creating new Windows Task...

REM Create task to run at startup
schtasks /create /tn "%TASK_NAME%" ^
    /tr "cmd.exe /c \"%BATCH_FILE%\"" ^
    /sc onstart ^
    /ru SYSTEM ^
    /f ^
    /v9

if %errorlevel% equ 0 (
    echo.
    echo ===============================================================================
    echo SUCCESS: Task created!
    echo ===============================================================================
    echo.
    echo The Super Trader Engine will now:
    echo   - Start automatically when Windows boots
    echo   - Run with auto-restart on crash
    echo   - Log all activity to engine_start.log
    echo.
    echo You can verify the task in:
    echo   Settings ^> Task Scheduler ^> Task Scheduler Library
    echo.
    echo Or manually start it with:
    echo   schtasks /run /tn "%TASK_NAME%"
    echo.
) else (
    echo.
    echo ERROR: Failed to create task. Error code: %errorlevel%
    echo.
)

pause
