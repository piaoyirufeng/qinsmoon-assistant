@echo off
setlocal
cd /d "%~dp0"
call run.bat --live %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
