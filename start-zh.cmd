@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if /i "%~d0"=="C:" if not defined JIXIANG_RELAY_HOME (
  echo 请解压到非 C 盘后再启动。
  pause
  exit /b 1
)
if exist "runtime\pythonw.exe" (
  start "" "runtime\pythonw.exe" -B server.py --open --lang zh
) else (
  python -B server.py --open --lang zh
  if errorlevel 1 pause
)
