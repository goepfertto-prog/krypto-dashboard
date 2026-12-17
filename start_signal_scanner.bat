@echo off
title Omniroute Trading Signal Watchdog
cd /d C:\Users\goepf\Desktop\Omniroute-Test

:loop
echo [%date% %time%] Pruefe Trading Signal Scanner...
tasklist /fi "imagename eq python.exe" | findstr /i "continuous_scanner.py" >nul
if %errorlevel% neq 0 (
    echo [%date% %time%] ⚠️ Scanner laeuft nicht! Starte neu...
    start /b python continuous_scanner.py >> continuous_scanner.log 2>&1
) else (
    echo [%date% %time%] ✓ Scanner laeuft stabil.
)

REM Warte 5 Minuten (300 Sekunden) bis zum naechsten Check
timeout /t 300 /nobreak >nul
goto loop
