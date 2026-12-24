@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"

set "PYEXE="
if exist "%~dp0python\python.exe" (
  set "PYEXE=%~dp0python\python.exe"
)
if not defined PYEXE if exist "%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe" (
  set "PYEXE=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe"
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
  echo [ERROR] Python not found. Install Python 3.10+ or edit run.bat.
  pause
  exit /b 1
)

%PYEXE% run.py %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
