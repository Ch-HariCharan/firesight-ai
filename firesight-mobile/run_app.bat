@echo off
title FireSight-AI Mobile Expo App
cd /d "%~dp0app"
echo ========================================================
echo   Starting FireSight-AI Mobile App (Expo)...
echo ========================================================
echo.
echo 1. Install dependencies first if not already done: npm install
echo 2. Scan the QR code using the free Expo Go app on iOS/Android!
echo.
npx expo start
pause
