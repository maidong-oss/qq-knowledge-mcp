; Inno only stages the payload; shared backend owns EXE/ZIP installation.
#ifndef PayloadDir
  #define PayloadDir "..\..\dist\QQKnowledge"
#endif
#ifndef OutputPath
  #define OutputPath "..\..\dist"
#endif
#define ReleaseVersion "0.2.0-rc.3-onboarding2"
[Setup]
AppId={{B5B8E94A-C824-4B3E-9E1F-F52BC6407072}
AppName=QQ Knowledge MCP
AppVersion={#ReleaseVersion}
AppPublisher=QQ Knowledge contributors
CreateAppDir=no
Uninstallable=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputPath}
OutputBaseFilename=QQKnowledge-{#ReleaseVersion}-windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
CloseApplications=no
RestartApplications=no
[Languages]
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[Files]
Source: "{#PayloadDir}\*"; DestDir: "{tmp}\qqk-payload"; Flags: ignoreversion recursesubdirs createallsubdirs deleteafterinstall
[Code]
var BackendCode: Integer;
function HasSwitch(Name: String): Boolean;
var I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Name) = 0 then Result := True;
end;
function PathArgument(Name, Option: String): String;
var Value: String;
begin
  Value := ExpandConstant('{param:' + Name + '|}');
  if Pos('"', Value) > 0 then RaiseException('Invalid path argument');
  if Value = '' then Result := ''
  else Result := ' ' + Option + ' "' + Value + '"';
end;
procedure CurStepChanged(CurStep: TSetupStep);
var Args, ProgramPath: String;
begin
  if CurStep <> ssPostInstall then Exit;
  BackendCode := 2;
  if WizardSilent then begin
    ProgramPath := ExpandConstant('{tmp}\qqk-payload\qqk.exe');
    Args := '--install-action install --non-interactive';
    if HasSwitch('/QQKCONFIRM') then Args := Args + ' --confirm';
    if HasSwitch('/QQKDEMO') then Args := Args + ' --demo';
    if HasSwitch('/QQKPROGRAMONLY') then Args := Args + ' --program-only';
    Args := Args + PathArgument('QQKROOT', '--install-dir')
      + PathArgument('QQKDATA', '--data-dir')
      + PathArgument('QQKCODEXHOME', '--codex-home')
      + PathArgument('QQKSKILLSHOME', '--skills-home');
  end else begin
    ProgramPath := ExpandConstant('{tmp}\qqk-payload\QQKnowledge.exe');
    Args := '--installer-ui install';
  end;
  if not Exec(ProgramPath, Args, '', SW_HIDE, ewWaitUntilTerminated, BackendCode) then
    BackendCode := 2;
end;
function GetCustomSetupExitCode(): Integer;
begin
  Result := BackendCode;
end;
procedure InitializeWizard();
begin
  BackendCode := 3;
end;
