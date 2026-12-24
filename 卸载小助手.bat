@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   Qinsmoon Assistant - Uninstall
echo ============================================================
echo.
choice /C YN /M "Uninstall Qinsmoon Assistant"
if errorlevel 2 exit /b 0

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1"
exit /b 0
