@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "PYEXE="
set "PYW="
if exist "%~dp0python\python.exe" (
  set "PYEXE=%~dp0python\python.exe"
  set "PYW=%~dp0python\pythonw.exe"
)
if not defined PYEXE if exist "%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe" (
  set "PYEXE=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe"
  set "PYW=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\pythonw.exe"
)
if not defined PYEXE (
  where py >nul 2>nul
  if not errorlevel 1 set "PYEXE=py -3"
)
if not defined PYEXE (
  where python >nul 2>nul
  if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE (
  echo [ERROR] Python not found.
  pause
  exit /b 1
)

if /I "%~1"=="--debug" (
  %PYEXE% control_panel.py
  pause
  exit /b %ERRORLEVEL%
)

if defined PYW if exist "%PYW%" (
  start "" "%PYW%" control_panel.py
  exit /b 0
)

start "" %PYEXE% control_panel.py
exit /b 0

