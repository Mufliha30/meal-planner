@echo off
cd /d "%~dp0"
echo Starting calorIQ at http://127.0.0.1:8000
py webapp.py
pause
