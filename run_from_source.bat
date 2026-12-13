@echo off
rem Runs the relay from source on Windows (the release has a ready-made .exe instead).
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed. Install it from python.org and tick "Add Python to PATH".
    pause
    exit /b
)
pip install -q -r requirements.txt
python relay.py %*
pause
