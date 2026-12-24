@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if /I "%~1"=="--debug" (
  call "%~dp0启动网页版.bat" --debug
  exit /b %ERRORLEVEL%
)

call "%~dp0启动桌面版.bat"
exit /b %ERRORLEVEL%
