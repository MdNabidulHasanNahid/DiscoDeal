@echo off
REM DiscoDeal - start the website. Then open http://localhost:8000 in your browser.
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
  echo Run setup.bat first.
  pause & exit /b 1
)
call venv\Scripts\activate.bat
echo Website: http://localhost:8000     Admin: http://localhost:8000/admin/dashboard.html     API docs: http://localhost:8000/docs
echo Press Ctrl+C to stop.
uvicorn backend.main:app --reload
pause
