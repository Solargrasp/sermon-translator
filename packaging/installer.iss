; Inno Setup script for the Windows installer.
[Setup]
AppName=Sermon Translator
AppVersion=0.1.0
DefaultDirName={autopf}\Sermon Translator
DefaultGroupName=Sermon Translator
OutputDir=..\dist
OutputBaseFilename=SermonTranslator-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Files]
Source: "..\dist\SermonTranslator\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Sermon Translator"; Filename: "{app}\SermonTranslator.exe"
Name: "{autodesktop}\Sermon Translator"; Filename: "{app}\SermonTranslator.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Run]
Filename: "{app}\SermonTranslator.exe"; Description: "Launch Sermon Translator"; Flags: nowait postinstall skipifsilent
