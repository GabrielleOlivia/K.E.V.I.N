@echo off
cd /d "%~dp0"
echo Installing Python serial-port library for K.E.V.I.N. live COM3 mode...
py -3 -m pip install pyserial
if errorlevel 1 (
  echo Install failed. Check Python and your internet connection.
) else (
  echo Done. You can now run start_windows.bat.
)
pause
