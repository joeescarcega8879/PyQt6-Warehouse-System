; Instalador de Windows (Inno Setup 6). Lo compila .github/workflows/build-windows.yml:
;   iscc /DAppVersion=1.0.0 packaging\warehouse.iss
; Empaqueta la carpeta que genera PyInstaller en dist\WarehouseSystem.
; Icono e imágenes: packaging/make_assets.py (salida en packaging\assets).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Warehouse System"
#define AppExe "WarehouseSystem.exe"

[Setup]
; AppId identifica la app para actualizar y desinstalar: no cambiarlo nunca.
AppId={{0734404C-0562-4DC8-9E88-3CDB8213565C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Joe Escarcega
AppCopyright=© Joe Escarcega
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription=Instalador de {#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Instalación por usuario: no pide permisos de administrador ({autopf} = %LOCALAPPDATA%\Programs).
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=WarehouseSystem-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
; Aspecto
WizardStyle=modern
WizardSizePercent=110
DisableWelcomePage=no
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
; Inno elige la imagen que mejor encaja con el escalado de la pantalla (100-200 %).
WizardImageFile=assets\wizard-100.bmp,assets\wizard-125.bmp,assets\wizard-150.bmp,assets\wizard-175.bmp,assets\wizard-200.bmp
WizardSmallImageFile=assets\wizard-small-100.bmp,assets\wizard-small-125.bmp,assets\wizard-small-150.bmp,assets\wizard-small-175.bmp,assets\wizard-small-200.bmp
WizardImageStretch=yes
; Si la app está abierta, la cierra para actualizarla y la vuelve a abrir.
CloseApplications=yes
RestartApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Messages]
spanish.WelcomeLabel1=Te damos la bienvenida a {#AppName}
spanish.WelcomeLabel2=Este asistente instalará {#AppName} {#AppVersion} en tu equipo.%n%nControla materiales, proveedores, recepciones y solicitudes de producción de tu almacén.%n%nAl abrirla por primera vez te pedirá la clave de licencia que recibiste.
spanish.FinishedHeadingLabel=¡{#AppName} está listo!
spanish.FinishedLabel={#AppName} se instaló correctamente. Ábrelo desde el acceso directo del escritorio o del menú Inicio.
spanish.ClickFinish=Haz clic en Finalizar para salir del asistente.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\WarehouseSystem\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Comment: "Inventario y producción"
Name: "{group}\Desinstalar {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon; Comment: "Inventario y producción"

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir {#AppName}"; Flags: nowait postinstall skipifsilent
