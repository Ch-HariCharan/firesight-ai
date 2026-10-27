@echo off
title FireSight-AI Dashboard & Mobile App
cd /d "e:\AG epics"
echo ========================================================
echo   Starting FireSight-AI Dashboard & Mobile App...
echo ========================================================
echo.
echo  - On your Laptop:  http://localhost:5000
echo  - On your Mobile:  http://192.168.29.80:5000/mobile
echo.
echo  (Connect your phone to the same Wi-Fi!)
echo ========================================================
python app.py
pause
