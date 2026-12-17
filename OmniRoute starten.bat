@echo off
title OmniRoute-Start
netstat -ano | findstr ":20128 " | findstr LISTENING >nul
if %errorlevel%==0 (
  echo OmniRoute laeuft bereits.
  start "" http://localhost:20128
  timeout /t 3 >nul
  exit /b
)
echo Starte OmniRoute ...
start "OmniRoute" cmd /k omniroute
timeout /t 8 >nul
start "" http://localhost:20128
