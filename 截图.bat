@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================================
echo   秦时明月小助手 - 截图工具
echo ============================================================
echo.
echo   1. 模拟器截图（推荐，不需要切换窗口）
echo   2. 全屏截图
echo   3. 打开截图文件夹
echo   4. 系统区域截图（Win+Shift+S）
echo.
choice /C 1234 /M "请选择"
if errorlevel 4 goto region
if errorlevel 3 goto folder
if errorlevel 2 goto desktop
if errorlevel 1 goto emu

:emu
python "%~dp0tools\screenshot_helper.py" emu
pause
exit /b 0

:desktop
python "%~dp0tools\screenshot_helper.py" desktop
pause
exit /b 0

:folder
if not exist "%~dp0collect\screenshots" mkdir "%~dp0collect\screenshots"
explorer "%~dp0collect\screenshots"
exit /b 0

:region
start "" ms-screenclip:
exit /b 0
