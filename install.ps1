param(
    [string]$Payload,
    [string]$Source,
    [string]$Root = 'C:\Users\Public\QinsmoonAssistant'
)

$ErrorActionPreference = 'Stop'
$app = Join-Path $Root 'app'
$stage = Join-Path $env:TEMP ('qsm_install_' + [guid]::NewGuid().ToString('N'))
$log = Join-Path $Root 'install.log'

function Write-Log($msg) {
    try {
        New-Item -ItemType Directory -Path $Root -Force | Out-Null
        Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date).ToString('s'), $msg) -Encoding UTF8
    } catch {}
}

try {
    Write-Log 'install start'
    if ($Source) {
        $src = (Resolve-Path -LiteralPath $Source).Path
    } else {
        New-Item -ItemType Directory -Path $stage -Force | Out-Null
        Write-Host '正在解压安装文件...'
        Expand-Archive -LiteralPath $Payload -DestinationPath $stage -Force
        $src = Get-ChildItem -LiteralPath $stage -Directory |
            Where-Object { Test-Path (Join-Path $_.FullName 'control_panel.py') } |
            Select-Object -First 1
        if ($src) { $src = $src.FullName } else { $src = $stage }
    }
    if (!(Test-Path (Join-Path $src 'control_panel.py'))) {
        throw '安装包内容不完整：找不到 control_panel.py'
    }

    Write-Host '正在停止旧版本...'
    Get-CimInstance Win32_Process |
        Where-Object {
            $_.ProcessId -ne $PID -and
            ($_.ExecutablePath -like "$Root*" -or $_.ExecutablePath -like '*QinsmoonAssistant*electron*')
        } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1

    Write-Host '正在复制程序...'
    if (Test-Path $app) { Remove-Item $app -Recurse -Force }
    New-Item -ItemType Directory -Path $app -Force | Out-Null
    Copy-Item (Join-Path $src '*') $app -Recurse -Force

    $srcRuntime = Join-Path $app 'desktop_app\electron'
    if (Test-Path $srcRuntime) {
        Write-Host '正在部署 Electron 运行时...'
        $dstRuntime = Join-Path $Root 'electron'
        if (Test-Path $dstRuntime) { Remove-Item $dstRuntime -Recurse -Force }
        Move-Item $srcRuntime $dstRuntime
    }

    Write-Host '正在创建快捷方式...'
    $ws = New-Object -ComObject WScript.Shell
    $desktop = [Environment]::GetFolderPath('Desktop')
    $programs = [Environment]::GetFolderPath('Programs')
    $target = Join-Path $app '启动小助手.bat'
    $icon = Join-Path $app 'assets\favicon.ico'

    $s = $ws.CreateShortcut((Join-Path $desktop '秦时明月小助手.lnk'))
    $s.TargetPath = $target
    $s.WorkingDirectory = $app
    $s.IconLocation = $icon
    $s.Save()

    $menu = Join-Path $programs '秦时明月小助手'
    New-Item -ItemType Directory -Path $menu -Force | Out-Null
    $s = $ws.CreateShortcut((Join-Path $menu '秦时明月小助手.lnk'))
    $s.TargetPath = $target
    $s.WorkingDirectory = $app
    $s.IconLocation = $icon
    $s.Save()
    $s = $ws.CreateShortcut((Join-Path $menu '卸载秦时明月小助手.lnk'))
    $s.TargetPath = (Join-Path $app '卸载小助手.bat')
    $s.WorkingDirectory = $app
    $s.Save()

    Write-Host '正在写入卸载信息...'
    $version = '0.9.11'
    $vfile = Join-Path $app 'version.txt'
    if (Test-Path $vfile) { $version = (Get-Content $vfile -Raw).Trim() }
    $key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\QinsmoonAssistant'
    New-Item -Path $key -Force | Out-Null
    Set-ItemProperty -Path $key -Name DisplayName -Value '秦时明月小助手'
    Set-ItemProperty -Path $key -Name DisplayVersion -Value $version
    Set-ItemProperty -Path $key -Name Publisher -Value 'piaoyirufeng'
    Set-ItemProperty -Path $key -Name InstallLocation -Value $app
    Set-ItemProperty -Path $key -Name DisplayIcon -Value $icon
    Set-ItemProperty -Path $key -Name UninstallString -Value ('"' + (Join-Path $app '卸载小助手.bat') + '"')
    Set-ItemProperty -Path $key -Name NoModify -Value 1 -Type DWord
    Set-ItemProperty -Path $key -Name NoRepair -Value 1 -Type DWord

    Write-Host '正在启动...'
    Start-Process -FilePath $target -WorkingDirectory $app
    Write-Log 'install done'
    Start-Sleep -Seconds 3
    Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
}
catch {
    Write-Log ('install failed: ' + $_.Exception.ToString())
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show("安装失败：`n" + $_.Exception.Message + "`n`n日志：" + $log, '秦时明月小助手', 'OK', 'Error') | Out-Null
    exit 1
}
