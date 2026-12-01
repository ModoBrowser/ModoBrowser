; Instalador do Foco para Windows (Inno Setup 6.3 ou mais novo).
; Rode depois do PyInstaller: iscc packaging\windows\foco.iss

#define AppName "Foco"
#define AppVersion "0.1.0"

[Setup]
AppId={{8C1F4E2A-5B7D-4C39-9E61-2F0A3D7B9C15}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Foco
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=Foco-Setup-windows
SetupIconFile=..\..\foco\assets\icon.ico
UninstallDisplayIcon={app}\Foco.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\..\dist\Foco\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\Foco.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\Foco.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Foco.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
