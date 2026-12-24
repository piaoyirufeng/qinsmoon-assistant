@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

rem Electron must run as a browser app, not as Node.
set "ELECTRON_RUN_AS_NODE="

rem Electron cannot start from a non-ASCII executable path. Keep the runtime
rem in an ASCII-only location and pass the (possibly Chinese) app path to it.
set "ELHOME=%PUBLIC%\QinsmoonAssistant\electron"
set "ELSRC=%~dp0desktop_app\electron\electron.exe"

if exist "%ELHOME%\electron.exe" goto run_electron
if exist "%ELSRC%" (
  echo First run: installing Electron runtime...
  if not exist "%ELHOME%" mkdir "%ELHOME%" >nul 2>nul
  robocopy "%~dp0desktop_app\electron" "%ELHOME%" /E /NFL /NDL /NJH /NJS /NP >nul
  if exist "%ELHOME%\electron.exe" goto run_electron
)

rem Development fallback: DSH's Electron runtime is already ASCII.
if exist "%USERPROFILE%\.dsh\electron\electron.exe" (
  set "ELHOME=%USERPROFILE%\.dsh\electron"
  goto run_electron
)

goto fallback_edge

:run_electron
start "" "%ELHOME%\electron.exe" "%~dp0desktop_app\main.js"
exit /b 0

:fallback_edge
set "PYW=%~dp0python\pythonw.exe"
if not exist "%PYW%" if exist "%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\pythonw.exe" (
  set "PYW=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\pythonw.exe"
)
if not exist "%PYW%" (
  echo [ERROR] No Electron runtime and no pythonw.exe found.
  pause
  exit /b 1
)
start "" "%PYW%" "%~dp0desktop.py"
exit /b 0
