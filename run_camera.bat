@echo off
title FireSight-AI Live Camera
cd /d "e:\AG epics"
echo ========================================================
echo   Starting FireSight-AI Live Camera Window...
echo ========================================================
echo.
echo Controls:
echo   - Press 'Q' or ESC to exit
echo   - Press 'K' to toggle Smoke Detection
echo   - Press 'M' to mute/unmute audio alarm
echo   - Press 'S' to save a snapshot
echo.
python main.py
pause
