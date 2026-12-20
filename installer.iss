; Instalador de Fat Snail (Inno Setup 6). Se instala en AppData: no pide permisos de administrador.
#define AppName "Fat Snail"

[Setup]
AppId={{B7C1F5A2-3D7E-4C55-9E21-5A1F0C6D8A11}
AppName={#AppName}
AppVersion=1.0
AppPublisher=Fat Snail
DefaultDirName={localappdata}\{#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=FatSnail-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\Launcher.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "dist\Launcher\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\Launcher.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\Launcher.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Launcher.exe"; Description: "Abrir {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\juego"
Type: files; Name: "{app}\settings.json"
