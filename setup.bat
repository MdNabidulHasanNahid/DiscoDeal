@echo off
REM DiscoDeal - one-time setup for Windows. Double-click this file, or run it in Command Prompt.
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 or newer from python.org and tick "Add Python to PATH".
  pause & exit /b 1
)

if not exist venv (
  echo Creating the virtual environment...
  python -m venv venv || (echo Could not create the virtual environment. & pause & exit /b 1)
)
call venv\Scripts\activate.bat

echo Installing packages...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt || (echo Package installation failed. & pause & exit /b 1)

python scripts\make_env.py || (pause & exit /b 1)

echo.
echo Creating the database and sample data...
python scripts\setup_database.py
if errorlevel 1 (
  echo.
  echo The database step failed. Make sure MySQL is running and the password in .env is right,
  echo then run:  venv\Scripts\activate  and  python scripts\setup_database.py
  pause & exit /b 1
)

echo.
echo Setup finished. Start the website by double-clicking start.bat
pause
