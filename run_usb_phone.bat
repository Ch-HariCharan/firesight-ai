@echo off
title FireSight-AI USB Phone Connect
cd /d "e:\AG epics"
echo ====================================================================
echo         FIRESIGHT-AI : CONNECT PHONE VIA USB WIRE (ADB)
echo ====================================================================
echo.

set "ADB_BIN=adb"
where adb >nul 2>nul
if errorlevel 1 (
    if exist "%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe" (
        set "ADB_BIN=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
    ) else (
        echo [ERROR] Could not find adb.exe!
        echo Make sure Android Studio SDK Platform-Tools are installed.
        pause
        exit /b 1
    )
)

echo [1/3] Checking wired Android phone via USB...
"%ADB_BIN%" devices
echo.
echo (If your phone shows 'unauthorized', tap ALLOW on your phone screen!)
echo.

"%ADB_BIN%" reverse tcp:5000 tcp:5000
if errorlevel 1 (
    echo.
    echo [WARNING] Could not bind USB port yet.
    echo Please make sure:
    echo   1. USB Debugging is turned ON in Developer Options on your phone.
    echo   2. Phone is unlocked and you tapped 'Allow USB debugging'.
    echo.
    pause
) else (
    echo [2/3] USB Reverse Tunnel active! (Phone localhost:5000 -^> Laptop:5000)
)

echo.
echo [3/3] Starting FireSight-AI Server...
echo ====================================================================
echo  ON YOUR PHONE, OPEN CHROME AND GO TO:
echo     http://localhost:5000/mobile
echo.
echo  (Tap Chrome Menu -> 'Add to Home screen' / 'Install app' to
echo   save FireSight-AI as an app icon on your phone!)
echo ====================================================================
echo.
python app.py
pause
