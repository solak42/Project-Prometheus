; Project Prometheus v1.0.1 — Realm Awakening
; Standalone Offline Windows Installer (Inno Setup 6)

#define MyAppName "Project Prometheus"
#define MyAppVersion "1.0.1"
#define MyAppVerName "Project Prometheus 1.0.1 — Realm Awakening"
#define MyAppPublisher "Project Prometheus (Local & Offline)"
#define MyAppExeName "ProjectPrometheus.exe"
#define MyDevDbPath "c:\Projects\Prometheus\data\prometheus.db"

[Setup]
AppId={{9F226025-8E41-4A0D-8D6F-E9CAFDA3DBDC}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppVerName}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=output
OutputBaseFilename=Project_Prometheus_Setup_1.0.1
SetupIconFile=prometheus.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut for Project Prometheus"; GroupDescription: "Shortcuts:"
Name: "importdevdb"; Description: "Create a verified backup and import my existing development worlds (c:\Projects\Prometheus\data\prometheus.db)"; GroupDescription: "Saved Worlds (Existing User Worlds Are Always Preserved):"; Flags: unchecked; Check: DevDbExists

[Dirs]
; Persistent writable user-data directory OUTSIDE Program Files (preserved on upgrade & uninstall)
Name: "{localappdata}\Project Prometheus\data"
Name: "{localappdata}\Project Prometheus\data\backups"
Name: "{localappdata}\Project Prometheus\data\checkpoints"

[Files]
Source: "dist\ProjectPrometheus\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "Launch Project Prometheus v1.0.1 — Realm Awakening"
Name: "{group}\Saved Worlds Folder"; Filename: "{localappdata}\Project Prometheus\data"; Comment: "Open persistent Project Prometheus worlds & backups folder"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "Launch Project Prometheus v1.0.1 — Realm Awakening"

[Run]
; Optional verified import of development SQLite database (creates backup first; never overwrites blindly)
Filename: "{app}\{#MyAppExeName}"; Parameters: "--import-db ""{#MyDevDbPath}"""; StatusMsg: "Verifying and importing development worlds..."; Flags: runhidden waituntilterminated; Tasks: importdevdb
; Optional launch after installation
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppVerName}"; Flags: nowait postinstall skipifsilent

[Code]
function DevDbExists: Boolean;
begin
  Result := FileExists('{#MyDevDbPath}');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
  Choice: Integer;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\Project Prometheus\data');
    if DirExists(DataDir) and (not UninstallSilent) then
    begin
      Choice := MsgBox(
        'Your saved worlds, chronicles, and SQLite backups are stored safely in:' + #13#10 +
        DataDir + #13#10#13#10 +
        'Do you want to PERMANENTLY DELETE your saved worlds and backups?' + #13#10 +
        'Click NO (recommended) to keep all saved worlds for future installations.',
        mbConfirmation,
        MB_YESNO or MB_DEFBUTTON2
      );
      if Choice = IDYES then
      begin
        DelTree(DataDir, True, True, True);
      end;
    end;
  end;
end;
