#ifndef BuildDir
  #define BuildDir "..\dist\QuietType"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif

[Setup]
AppId={{EA26D260-8240-4D14-B228-A5A265E2DF0A}
AppName=QuietType
AppVersion=0.1.0
AppPublisher=QuietType contributors
AppCopyright=QuietType contributors
DefaultDirName={localappdata}\Programs\QuietType
DefaultGroupName=QuietType
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
OutputDir={#OutputDir}
OutputBaseFilename=QuietType-0.1.0-Windows-Setup
SetupIconFile=quiettype.ico
UninstallDisplayIcon={app}\QuietType.exe
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
DisableProgramGroupPage=yes
UninstallDisplayName=QuietType

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#BuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\QuietType"; Filename: "{app}\QuietType.exe"
Name: "{autodesktop}\QuietType"; Filename: "{app}\QuietType.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\QuietType.exe"; Description: "Open QuietType"; Flags: nowait postinstall skipifsilent
