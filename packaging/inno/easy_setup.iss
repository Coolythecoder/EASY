#define MyAppName "E@SY"
#define MyAppVersion "0.6.0-alpha"
#define PortableRoot "..\..\dist\releases\EASY-v0.6.0-alpha-windows-portable"

[Setup]
AppId={{85C90B37-7D9C-4BC6-9DE9-EF245E0B87D1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\E@SY
DefaultGroupName=E@SY
OutputBaseFilename=EASY_Setup_v0.6.0-alpha
PrivilegesRequired=lowest
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "{#PortableRoot}\easy.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PortableRoot}\E@SY Studio.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PortableRoot}\README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PortableRoot}\VERSION.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PortableRoot}\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PortableRoot}\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist
Source: "{#PortableRoot}\ROADMAP.md"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist
Source: "{#PortableRoot}\docs\*"; DestDir: "{app}\docs"; Flags: recursesubdirs createallsubdirs ignoreversion skipifsourcedoesntexist
Source: "{#PortableRoot}\examples\*"; DestDir: "{app}\examples"; Flags: recursesubdirs createallsubdirs ignoreversion skipifsourcedoesntexist
Source: "{#PortableRoot}\scripts\*"; DestDir: "{app}\scripts"; Flags: recursesubdirs createallsubdirs ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\E@SY Studio"; Filename: "{app}\E@SY Studio.exe"
Name: "{group}\E@SY Doctor"; Filename: "{app}\easy.exe"; Parameters: "doctor"
Name: "{group}\E@SY Setup Check"; Filename: "{app}\easy.exe"; Parameters: "setup-check"
Name: "{group}\E@SY Documentation"; Filename: "{app}\docs\README.md"
Name: "{commondesktop}\E@SY Studio"; Filename: "{app}\E@SY Studio.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Registry]
Root: HKCU; Subkey: "Software\Classes\.easy"; ValueType: string; ValueName: ""; ValueData: "EasyLang.Source.1"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\.easyc"; ValueType: string; ValueName: ""; ValueData: "EasyLang.Bytecode.1"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\EasyLang.Source.1"; ValueType: string; ValueName: ""; ValueData: "E@SY Source File"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\EasyLang.Source.1"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "E@SY Source File"
Root: HKCU; Subkey: "Software\Classes\EasyLang.Source.1\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\E@SY Studio.exe,0"
Root: HKCU; Subkey: "Software\Classes\EasyLang.Source.1\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\easy.exe"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\EasyLang.Bytecode.1"; ValueType: string; ValueName: ""; ValueData: "E@SY Compiled Game"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\EasyLang.Bytecode.1"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "E@SY Compiled Game"
Root: HKCU; Subkey: "Software\Classes\EasyLang.Bytecode.1\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\E@SY Studio.exe,0"
Root: HKCU; Subkey: "Software\Classes\EasyLang.Bytecode.1\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\easy.exe"" ""%1"""

[Run]
Filename: "{app}\E@SY Studio.exe"; Description: "Launch E@SY Studio"; Flags: nowait postinstall skipifsilent
