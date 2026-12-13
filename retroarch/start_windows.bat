@echo off
echo PSIV Auto-Tracker for RetroArch
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed. Install it from python.org and tick "Add Python to PATH".
    pause
    exit /b
)
echo [1/2] Checking and installing dependencies...
pip install -q -r requirements.txt
echo [2/2] Relay running. Open http://127.0.0.1:8080/ and leave this window open while playing.
python relay_retroarch.py %*
pause
