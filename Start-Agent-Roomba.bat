@echo off
chcp 65001 >nul
title Agent Roomba
cd /d "%~dp0"

REM Prefer installed console script, else local module, else dist exe
where agent-roomba >nul 2>&1
if %ERRORLEVEL%==0 (
  agent-roomba dashboard
  goto :eof
)

if exist "%~dp0dist\AgentRoomba.exe" (
  "%~dp0dist\AgentRoomba.exe"
  goto :eof
)

python -m agent_roomba.launcher 2>nul
if %ERRORLEVEL%==0 goto :eof

py -3 -m agent_roomba.launcher 2>nul
if %ERRORLEVEL%==0 goto :eof

echo Agent Roomba not installed.
echo Run install.bat once, or build dist\AgentRoomba.exe via scripts\build_exe.ps1
pause
exit /b 1
