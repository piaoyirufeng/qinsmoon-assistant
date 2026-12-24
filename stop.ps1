param([string]$Root = 'C:\Users\Public\QinsmoonAssistant\app')

$ErrorActionPreference = 'SilentlyContinue'
$electronRoot = 'C:\Users\Public\QinsmoonAssistant\electron'

Get-CimInstance Win32_Process |
  Where-Object {
    $_.ProcessId -ne $PID -and
    (
      $_.ExecutablePath -like "$Root*" -or
      $_.ExecutablePath -like "$electronRoot*" -or
      $_.CommandLine -like "*$Root*"
    )
  } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
