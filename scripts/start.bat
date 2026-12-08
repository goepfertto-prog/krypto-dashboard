@echo off
echo.
echo ╔════════════════════════════════════════════════════════════╗
echo ║          🚀 SUPER TRADER ENGINE - STARTING 🚀            ║
echo ╚════════════════════════════════════════════════════════════╝
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found. Please install Python 3.9+
    pause
    exit /b 1
)

REM Check if .env exists
if not exist .env (
    echo ❌ .env file not found!
    echo Please create .env with TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID
    pause
    exit /b 1
)

REM Start the engine
echo 🔧 Starting Super Trader Engine...
echo.

python super_trader_engine.py

pause
