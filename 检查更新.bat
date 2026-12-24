@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"

set "PYEXE="
if exist "%~dp0python\python.exe" set "PYEXE=%~dp0python\python.exe"
if not defined PYEXE if exist "%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe" set "PYEXE=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe"
if not defined PYEXE (
  where py >nul 2>nul
  if not errorlevel 1 set "PYEXE=py -3"
)
if not defined PYEXE (
  where python >nul 2>nul
  if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE (
  echo [ERROR] 没有找到 Python。
  pause
  exit /b 1
)

echo ============================================================
echo  秦时明月小助手 - 检查更新
echo ============================================================
echo  更新前请先关闭控制台（关闭小助手窗口）。
echo.
%PYEXE% updater.py
echo.
pause
