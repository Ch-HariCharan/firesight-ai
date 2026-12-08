@echo off
title FireSight-AI Phone Tunnel
cd /d "e:\AG epics"
echo ====================================================================
echo             FIRESIGHT-AI : RUN ON YOUR MOBILE PHONE
echo ====================================================================
echo.
echo [1/2] Launching FireSight AI Server in a separate window...
start "FireSight-AI Server" cmd /k "cd /d e:\AG epics && python app.py"
echo Waiting 5 seconds for AI models to load...
timeout /t 5 /nobreak >nul
echo.
echo [2/2] Opening secure HTTPS link for your phone + phone camera...
echo.
echo ====================================================================
echo  OPEN THE https://...a.pinggy.link URL BELOW ON YOUR PHONE
echo  AND ADD "/mobile" AT THE END!
echo  Example: https://xxxxxx.a.pinggy.link/mobile
echo ====================================================================
echo.
ssh -p 443 -t -o StrictHostKeyChecking=no -R0:localhost:5000 qr@a.pinggy.io
pause
