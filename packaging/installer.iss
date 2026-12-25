; iscc packaging\installer.iss  ->  dist\BeatreelSetup.exe
#define Version GetEnv("BEATREEL_VERSION")

[Setup]
AppId={{6E6B0C7B-4C0A-4E0E-9B39-7B7B0E7B9F52}
AppName=Beatreel
AppVersion={#Version}
AppPublisher=Beatreel
AppSupportURL=https://github.com/albertomercurio/beatreel
DefaultDirName={autopf}\Beatreel
; si installa solo per l'utente: nessuna password di amministratore
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\dist
OutputBaseFilename=BeatreelSetup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\Beatreel.exe
WizardStyle=modern
Compression=lzma2/normal
LZMANumBlockThreads=4
LZMAUseSeparateProcess=yes
CloseApplications=yes

[Languages]
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[InstallDelete]
; un aggiornamento non deve lasciare in giro pezzi della versione precedente
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Beatreel\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\build\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView

[Icons]
Name: "{autoprograms}\Beatreel"; Filename: "{app}\Beatreel.exe"
Name: "{autodesktop}\Beatreel"; Filename: "{app}\Beatreel.exe"

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Installo un componente di Windows..."; Check: NeedsWebView
Filename: "{app}\Beatreel.exe"; Description: "Apri Beatreel"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\Beatreel"

[Code]
const Client = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

{ La finestra del programma usa WebView2: c'è su Windows 11 e su quasi tutti i Windows 10. }
function NeedsWebView: Boolean;
var Found: String;
begin
  Result := not (
    (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\' + Client, 'pv', Found) and (Found <> '') and (Found <> '0.0.0.0')) or
    (RegQueryStringValue(HKCU, 'Software\' + Client, 'pv', Found) and (Found <> '') and (Found <> '0.0.0.0')));
end;
