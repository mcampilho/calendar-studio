@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto dependencies
where python >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.11 or later and add it to PATH.
  goto failed
)
python -m venv .venv
if errorlevel 1 goto failed
:dependencies
if exist ".venv\dependencias.ok" goto launch
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
type nul > ".venv\dependencias.ok"
:launch
".venv\Scripts\python.exe" calendar_studio.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Could not start calendar-studio.
pause
exit /b 1
