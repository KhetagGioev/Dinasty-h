#define AppName "Dinasty/h"
#define AppVersion "3.2.2"
#define AppPublisher "Dinasty/h"
#define AppExeName "Dinasty-h.exe"

[Setup]
AppId={{B56B2C7D-9F33-4F1B-AD27-21D9C93A0A42}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName=C:\Dinasty-h
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=Dinasty-h-Setup
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExeName}
CloseApplications=yes
RestartApplications=no
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "dist\Dinasty-h\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\Dinasty/h"; Filename: "{app}\{#AppExeName}"
Name: "{autoprograms}\Dinasty/h"; Filename: "{app}\{#AppExeName}"
