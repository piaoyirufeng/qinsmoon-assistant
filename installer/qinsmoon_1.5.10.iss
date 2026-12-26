#define MyAppName "秦时明月小助手"
#define MyAppVersion "1.5.10"
#define MyAppPublisher "piaoyirufeng"
#define MyAppDir "{localappdata}\Programs\QinsmoonAssistant"
#define ElectronDir "C:\Users\Public\QinsmoonAssistant\electron"

[Setup]
AppId={{A3C7C4B8-7F2E-4A2C-9D3D-7E4D5C6A9B11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={#MyAppDir}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\免责协议.txt
OutputDir=C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\dist
OutputBaseFilename=秦时明月小助手_安装_v1.5.10
SetupIconFile=C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\assets\favicon.ico
UninstallDisplayIcon={app}\assets\favicon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
CloseApplications=yes
RestartApplications=no
DisableDirPage=no
DisableReadyPage=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\dist\秦时明月小助手_v1.5.10\*"; DestDir: "{app}"; Excludes: "desktop_app\electron\*,logs\*,config.yaml,gui_settings.json,update_config.json,install.ps1,安装小助手.bat"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\dist\秦时明月小助手_v1.5.10\desktop_app\electron\*"; DestDir: "{#ElectronDir}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\dist\秦时明月小助手_v1.5.10\config.yaml"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "C:\Users\24222\Documents\deepseek-harness\default-workspace\qinsmoon_treasure_bot\dist\秦时明月小助手_v1.5.10\update_config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\启动小助手.exe"; WorkingDir: "{app}"; IconFilename: "{app}\assets\favicon.ico"
Name: "{group}\{#MyAppName}"; Filename: "{app}\启动小助手.exe"; WorkingDir: "{app}"; IconFilename: "{app}\assets\favicon.ico"
Name: "{group}\卸载{#MyAppName}"; Filename: "{uninstallexe}"; IconFilename: "{app}\assets\favicon.ico"

[Run]
Filename: "{app}\启动小助手.exe"; WorkingDir: "{app}"; Description: "启动{#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\stop.ps1"" -Root ""{app}"""; Flags: runhidden; RunOnceId: "StopQinsmoon"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
  StopScript: String;
begin
  Result := '';
  StopScript := ExpandConstant('{app}\stop.ps1');
  if FileExists(StopScript) then
  begin
    Exec('powershell.exe',
      '-NoProfile -ExecutionPolicy Bypass -File "' + StopScript + '" -Root "' + ExpandConstant('{app}') + '"',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Sleep(800);
  end;
end;

[UninstallDelete]
Type: filesandordirs; Name: "{#ElectronDir}"
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}"
