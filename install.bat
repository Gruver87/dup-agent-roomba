@echo off
chcp 65001 >nul
title Agent Roomba — install
cd /d "%~dp0"

echo.
echo  Agent Roomba — простая установка / simple install
echo  -------------------------------------------------
echo.

where powershell >nul 2>&1
if errorlevel 1 (
  echo PowerShell not found. Install Python 3.11+ and run:
  echo   python -m pip install -e .
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install_windows.ps1"
set ERR=%ERRORLEVEL%
echo.
if %ERR% neq 0 (
  echo Install failed. See messages above.
  pause
  exit /b %ERR%
)

echo.
echo Готово. На рабочем столе ярлык "Agent Roomba".
echo Done. Desktop shortcut "Agent Roomba".
echo.
pause
exit /b 0
