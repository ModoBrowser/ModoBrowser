; Instalador do MODO para Windows (Inno Setup 6.3 ou mais novo).
; Rode depois do PyInstaller: iscc packaging\windows\modo.iss

#define AppName "MODO"
#define AppVersion "0.2.0"

[Setup]
AppId={{8C1F4E2A-5B7D-4C39-9E61-2F0A3D7B9C15}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=MODO
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=MODO-Setup-windows
SetupIconFile=..\..\modo\assets\icon.ico
UninstallDisplayIcon={app}\MODO.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Atualização automática: o instalador fecha o MODO aberto antes de trocar os arquivos.
CloseApplications=force

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\..\dist\MODO\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\MODO.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\MODO.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MODO.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; Na atualização silenciosa feita pelo próprio app, abre o MODO de novo ao terminar.
Filename: "{app}\MODO.exe"; Flags: nowait; Check: WizardSilent
