@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if /i "%~d0"=="C:" if not defined JIXIANG_RELAY_HOME (
  echo Extract this folder to a drive other than C and try again.
  pause
  exit /b 1
)
if exist "runtime\pythonw.exe" (
  start "" "runtime\pythonw.exe" -B server.py --open --lang en
) else (
  python -B server.py --open --lang en
  if errorlevel 1 pause
)
