; Instalador de Windows (Inno Setup 6). Lo compila .github/workflows/build-windows.yml:
;   iscc /DAppVersion=1.0.0 packaging\warehouse.iss
; Empaqueta la carpeta que genera PyInstaller en dist\WarehouseSystem.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; AppId identifica la app para actualizar y desinstalar: no cambiarlo nunca.
AppId={{0734404C-0562-4DC8-9E88-3CDB8213565C}
AppName=Warehouse System
AppVersion={#AppVersion}
AppPublisher=Joe Escarcega
DefaultDirName={autopf}\Warehouse System
DefaultGroupName=Warehouse System
DisableProgramGroupPage=yes
; Instalación por usuario: no pide permisos de administrador ({autopf} = %LOCALAPPDATA%\Programs).
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=WarehouseSystem-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\WarehouseSystem.exe

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\WarehouseSystem\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Warehouse System"; Filename: "{app}\WarehouseSystem.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Warehouse System"; Filename: "{app}\WarehouseSystem.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\WarehouseSystem.exe"; Description: "{cm:LaunchProgram,Warehouse System}"; Flags: nowait postinstall skipifsilent
