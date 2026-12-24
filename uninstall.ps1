$ErrorActionPreference = 'SilentlyContinue'
$root = 'C:\Users\Public\QinsmoonAssistant'

# Stop panel, Electron, Python, ADB processes from this installation.
Get-CimInstance Win32_Process |
  Where-Object {
    $_.ProcessId -ne $PID -and
    ($_.ExecutablePath -like "$root*" -or $_.ExecutablePath -like '*QinsmoonAssistant*electron*')
  } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Start-Sleep -Seconds 1

$desktop = [Environment]::GetFolderPath('Desktop')
$programs = [Environment]::GetFolderPath('Programs')
Remove-Item (Join-Path $desktop '秦时明月小助手.lnk') -Force
Remove-Item (Join-Path $programs '秦时明月小助手') -Recurse -Force
Remove-Item 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\QinsmoonAssistant' -Recurse -Force

# The uninstaller itself lives inside $root; let a detached script remove it
# after this process has exited.
$cleanup = Join-Path $env:TEMP ('qsm_uninstall_' + [guid]::NewGuid().ToString('N') + '.ps1')
@"
Set-Location `$env:TEMP
Start-Sleep -Seconds 3
Remove-Item '$root' -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item '$cleanup' -Force -ErrorAction SilentlyContinue
"@ | Set-Content -LiteralPath $cleanup -Encoding UTF8
Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-WindowStyle','Hidden','-File',$cleanup -WorkingDirectory $env:TEMP -WindowStyle Hidden
