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
; Tells Windows to refresh icons when Setup finishes, so File Explorer shows the new app icon
; instead of a cached old one.
ChangesAssociations=yes
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Sermon Translator
VersionInfoDescription=Sermon Translator Setup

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

[Code]
{ Updating a USB (portable) install: portable installs leave nothing on the computer, so Setup
  can't remember them. Look for one on drives D: to Z: (a folder with SermonTranslator.exe and
  portable.txt) and, if found, suggest that folder and tick "Portable" automatically. }
var
  PortableDir: String;

function FindPortableInstall(): String;
var
  D: Integer;
  Root: String;
  FR: TFindRec;
begin
  Result := '';
  for D := Ord('D') to Ord('Z') do
  begin
    Root := Chr(D) + ':\';
    if DirExists(Root) and FindFirst(Root + '*', FR) then
    begin
      try
        repeat
          if ((FR.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0) and (FR.Name <> '.') and (FR.Name <> '..') then
            if FileExists(Root + FR.Name + '\portable.txt') and FileExists(Root + FR.Name + '\SermonTranslator.exe') then
            begin
              Result := Root + FR.Name;
              Exit;
            end;
        until not FindNext(FR);
      finally
        FindClose(FR);
      end;
    end;
  end;
end;

procedure InitializeWizard();
begin
  PortableDir := FindPortableInstall();
  if PortableDir <> '' then
  begin
    WizardForm.DirEdit.Text := PortableDir;
    if not WizardSilent() then
      MsgBox('Found your portable (USB) install at:' + #13#10 + PortableDir + #13#10#13#10 +
             'Setup will update it there and keep your settings, glossary, API key and downloaded models.' + #13#10 +
             'To install somewhere else instead, change the folder on the next page.', mbInformation, MB_OK);
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  { Tick "Portable" when updating the USB install found above. }
  if (CurPageID = wpSelectTasks) and (PortableDir <> '') and
     (CompareText(WizardDirValue(), PortableDir) = 0) then
    WizardSelectTasks('portable');
end;
