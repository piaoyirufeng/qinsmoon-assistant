@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================================
echo   秦时明月小助手 - 安装
echo ============================================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Source "%~dp0." -Root "C:\Users\Public\QinsmoonAssistant"
exit /b %ERRORLEVEL%
