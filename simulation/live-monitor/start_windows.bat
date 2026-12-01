@echo off
cd /d "%~dp0"
py -3 server.py
if errorlevel 1 (
  echo.
  echo Python 3 is required. Try: py -3 --version
  pause
)
