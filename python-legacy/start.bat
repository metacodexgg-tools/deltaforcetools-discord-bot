@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================
echo   DeltaForce Tools Bot - One Click Start
echo ==========================================
echo.
echo Starting...
python run.py
pause
