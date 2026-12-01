; Inno Setup script for the Windows installer.
; Version, file name and edition are passed in by build_windows.ps1.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef OutputName
  #define OutputName "SermonTranslator-Setup"
#endif
#ifndef Edition
  #define Edition "Standard"
#endif

[Setup]
; Fixed AppId: both editions and all versions install over each other (upgrades in place).
AppId={{6B0E8B7C-3F1A-4C5E-9A62-5E0D9C1F7A41}
AppName=Sermon Translator
AppVersion={#AppVersion}
AppVerName=Sermon Translator {#AppVersion} ({#Edition})
AppPublisher=Sermon Translator
DefaultDirName={autopf}\Sermon Translator
DefaultGroupName=Sermon Translator
UninstallDisplayName=Sermon Translator
UninstallDisplayIcon={app}\SermonTranslator.exe
OutputDir=..\dist
OutputBaseFilename={#OutputName}
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
CloseApplications=yes
; Portable (USB) installs leave nothing on the computer: no uninstaller or registry entry.
Uninstallable=not WizardIsTaskSelected('portable')
WizardStyle=modern
SetupIconFile=icon.ico
DisableProgramGroupPage=yes

[Files]
Source: "..\dist\SermonTranslator\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "portable.txt"; DestDir: "{app}"; Tasks: portable

[InstallDelete]
; Remove files from a previous version/edition so they don't linger.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\Sermon Translator"; Filename: "{app}\SermonTranslator.exe"; Tasks: not portable
Name: "{autodesktop}\Sermon Translator"; Filename: "{app}\SermonTranslator.exe"; Tasks: desktopicon and not portable

[Tasks]
Name: "portable"; Description: "Portable (USB drive): keep everything in the folder chosen on the previous page, including the API key, speech model and offline translation. Nothing is added to this computer."; Flags: unchecked
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Run]
Filename: "{app}\SermonTranslator.exe"; Description: "Launch Sermon Translator"; Flags: nowait postinstall skipifsilent
