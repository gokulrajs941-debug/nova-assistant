; Inno Setup script for Nova  (compile: ISCC build\nova.iss -> build\installer\Nova-Setup.exe)
#define AppName "Nova"
#define AppVersion "1.1.0"
; the build lives on C: (D: is too small for it) - see PROJECT_NOTES
#define Build GetEnv("USERPROFILE") + "\NovaBuild"

[Setup]
AppId={{6F1C2B9E-4E2A-4C8B-9A51-NOVA00000001}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Gokul
DefaultDirName={autopf}\Nova
DefaultGroupName=Nova
; per-user install by default (no admin needed), user can pick all-users in the dialog
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Build}\installer
OutputBaseFilename=Nova-Setup
SetupIconFile=nova.ico
UninstallDisplayIcon={app}\Nova.exe
Compression=lzma2/fast
SolidCompression=no
; the app is ~5 GB (torch + CUDA + models) - an exe can't hold more than ~2 GB of data,
; so the rest goes into Nova-Setup-1.bin etc next to it (keep them in the same folder)
DiskSpanning=yes
DiskSliceSize=max
WizardStyle=modern
LicenseFile=license.txt

[Tasks]
Name: "desktopicon"; Description: "Desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start Nova when I log in"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "{#Build}\dist\Nova\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Nova"; Filename: "{app}\Nova.exe"
Name: "{group}\Uninstall Nova"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Nova"; Filename: "{app}\Nova.exe"; Tasks: desktopicon
Name: "{userstartup}\Nova"; Filename: "{app}\Nova.exe"; Tasks: startup

[Run]
Filename: "{app}\Nova.exe"; Description: "Start Nova now"; Flags: nowait postinstall skipifsilent

; my data (%LOCALAPPDATA%\Nova: faces, notes, what it learned) is left alone on uninstall on purpose
