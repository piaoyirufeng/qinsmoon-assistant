@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "PYEXE=%~dp0python\python.exe"
set "PYW=%~dp0python\pythonw.exe"
set "URLFILE=%~dp0logs\panel_url.txt"
if not exist "%PYEXE%" if exist "%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe" (
  set "PYEXE=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe"
  set "PYW=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\pythonw.exe"
)

if /I "%~1"=="--debug" (
  if not exist "%PYEXE%" (
    echo [ERROR] Python runtime not found.
    pause
    exit /b 1
  )
  "%PYEXE%" control_panel.py
  pause
  exit /b %ERRORLEVEL%
)

if not exist "%PYW%" (
  echo [ERROR] pythonw.exe not found. Please extract the complete package.
  pause
  exit /b 1
)

if exist "%URLFILE%" del /q "%URLFILE%" >nul 2>nul
start "" "%PYW%" control_panel.py --no-browser

set /a WAIT_TRIES=0
:wait_panel
if exist "%URLFILE%" goto panel_ready
set /a WAIT_TRIES+=1
if %WAIT_TRIES% geq 15 goto panel_failed
timeout /t 1 /nobreak >nul
goto wait_panel

:panel_failed
echo.
echo [ERROR] Control panel did not start within 15 seconds.
echo Run "启动网页版.bat --debug" to see the error message.
pause
exit /b 1

:panel_ready
set "PANEL_URL=http://127.0.0.1:8767"
set /p PANEL_URL=<"%URLFILE%"

echo.
echo ============================================================
echo   Qin Shimingyue Assistant
echo   Control panel: %PANEL_URL%
echo ============================================================
echo.
echo If the browser does not open, copy the address above.
start "" "%PANEL_URL%"
timeout /t 2 /nobreak >nul
exit /b 0
