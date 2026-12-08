@echo off
title FireSight-AI Mobile Backend Gateway
cd /d "%~dp0backend"
echo ========================================================
echo   Starting FireSight-AI Mobile Backend (FastAPI)...
echo ========================================================
echo.
echo Make sure your phone is connected to the same Wi-Fi network!
echo.
python main.py
pause
