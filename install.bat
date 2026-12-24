@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Payload "%~dp0payload.zip" -Root "C:\Users\Public\QinsmoonAssistant"
exit /b %ERRORLEVEL%
