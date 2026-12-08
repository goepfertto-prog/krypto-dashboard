@echo off
REM Start Super Trader Engine in continuous mode
REM This script runs the trading engine in the background

echo Starting Super Trader Engine...
echo Log file: trader_engine.log

REM Start Python process without blocking
start "" python cli.py start

echo Engine started! Check trader_engine.log for details.
pause
