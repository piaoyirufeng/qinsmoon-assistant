@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist "github_token.txt" (
  echo [错误] 还没有配置 github_token.txt
  echo 请先双击：配置GitHubToken.bat
  pause
  exit /b 1
)

set "PYEXE=%~dp0python\python.exe"
if not exist "%PYEXE%" if exist "%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe" (
  set "PYEXE=%USERPROFILE%\Desktop\AzurLaneAutoScript\toolkit\python.exe"
)
if not exist "%PYEXE%" (
  echo [错误] 找不到 python.exe，请在完整包目录运行，或安装 Python。
  pause
  exit /b 1
)

echo ============================================================
echo  发布新版本到 GitHub Releases
echo ============================================================
echo.

"%PYEXE%" publish_release.py --replace
set CODE=%ERRORLEVEL%
echo.
if %CODE%==0 (
  echo [完成] Release 已发布。
) else (
  echo [失败] 发布失败，错误码 %CODE%。
)
pause
exit /b %CODE%
