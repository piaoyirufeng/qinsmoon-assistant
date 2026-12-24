@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================================
echo  配置 GitHub Token
echo ============================================================
echo.
echo 请先在 GitHub 生成 Fine-grained Token：
echo   https://github.com/settings/tokens?type=beta
echo.
echo 仓库选择：piaoyirufeng/qinsmoon-assistant
echo 权限：
echo   Contents        Read and write
echo   Metadata        Read-only（自动）
echo.
echo 生成后复制 Token（github_pat_ 开头），粘贴到这里按回车。
echo Token 只保存在本机 github_token.txt，不会提交到仓库。
echo.

set /p TOKEN=Token: 
if "%TOKEN%"=="" (
  echo.
  echo [错误] Token 不能为空。
  pause
  exit /b 1
)

> "%~dp0github_token.txt" echo %TOKEN%
echo.
echo [完成] 已写入 %~dp0github_token.txt
echo 现在可以运行：发布新版本.bat
pause
