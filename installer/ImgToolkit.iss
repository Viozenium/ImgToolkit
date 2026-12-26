; Installer di ImgToolkit (Inno Setup 6.4 o successivo).

; Per creare l'exe, apri questo file con Inno Setup e premi Compila.
; Il risultato è un unico file, dist\ImgToolkit-<versione>-setup.exe

; La versione viene letta da pyproject.toml, per una nuova release basta cambiarla lì (e in info.py, che la mostra nell'app).

#define Radice AddBackslash(SourcePath) + "..\"

#ifndef MyAppName
  #define MyAppName "ImgToolkit"
#endif

#ifndef MyAppId
  #define MyAppId "C2A94E17-83B6-4D5F-A0E1-6F27D9B85C34"
#endif

#ifndef VecchioId
  #define VecchioId "7E3B1C42-5D8A-4F16-9B2E-1A9C4D6F8B31"
#endif
; Identifica il programma nella barra delle applicazioni: è lo stesso APP_ID di theme.py, vanno cambiati insieme.
#define AppUserId "Mizu.ImgToolkit"

#define MyAppVersion ReadIni(Radice + "pyproject.toml", "project", "version", "")
#if MyAppVersion == ""
  #error Versione non trovata in pyproject.toml
#endif

; Scaricati solo se sul PC mancano.
; Gli hash sono quelli ufficiali, se il file non corrisponde il Setup lo rifiuta.
#define PythonVersione "3.13.17"
#define PythonUrl "https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe"
#define PythonSha256 "5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190"
#define VcUrl "https://download.visualstudio.microsoft.com/download/pr/78d061c5-9ef3-42ab-98ed-3309d1095dc4/9C02C9ED120F671B900E6B9471D890E3B2414117A7E53F4AE2E855466FA2B7C9/VC_redist.x64.exe"
#define VcSha256 "9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9"

; Oltre questa lunghezza i file di PyTorch supererebbero i 260 caratteri di Windows.
#define MaxCartella 90

[Setup]
AppId={{{#MyAppId}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Mizu
AppPublisherURL=https://github.com/Viozenium
VersionInfoVersion={#MyAppVersion}

; Senza diritti di amministratore, l'app scrive i risultati nella sua cartella, cosa che in "Program Files" non potrebbe fare.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Radice}dist
OutputBaseFilename=ImgToolkit-{#MyAppVersion}-setup
SetupIconFile={#Radice}icon.ico
UninstallDisplayIcon={app}\icon.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
SetupLogging=yes

[Languages]
Name: "italiano"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "dipendenze"; Description: "Installa tutte le dipendenze (PyTorch, OpenCLIP, FAISS, NumPy, Pillow, safetensors)"; GroupDescription: "Dipendenze (serve Internet):"
Name: "dipendenze\cuda"; Description: "PyTorch con CUDA 13.0, per schede NVIDIA (circa 2 GB da scaricare)"; Flags: exclusive
Name: "dipendenze\cpu"; Description: "PyTorch solo processore (circa 300 MB da scaricare), analisi più lente"; Flags: exclusive unchecked

[Dirs]
; Se esiste, il Finder scarica qui il modello CLIP invece che nella cache utente.
Name: "{app}\models"

[Files]
Source: "{#Radice}*.py"; DestDir: "{app}"; Excludes: "tempCodeRunnerFile.py,setup.py,test_*.py"; Flags: ignoreversion
Source: "{#Radice}pyproject.toml"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Radice}README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Radice}LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Radice}icon.ico"; DestDir: "{app}"; Flags: ignoreversion

; Deve restare l'ultimo, appena copiato installa le dipendenze, e i collegamenti creati subito dopo puntano così al Python giusto.
Source: "installa_dipendenze.py"; DestDir: "{app}"; Flags: ignoreversion; AfterInstall: InstallaDipendenze

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{code:Programma|launcher.py}"; Parameters: "{code:Parametri|launcher.py}"; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"; AppUserModelID: "{#AppUserId}"
Name: "{group}\Manuale d'uso"; Filename: "{code:Programma|manual.py}"; Parameters: "{code:Parametri|manual.py}"; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"
Name: "{group}\Disinstalla {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{code:Programma|launcher.py}"; Parameters: "{code:Parametri|launcher.py}"; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"; AppUserModelID: "{#AppUserId}"; Tasks: desktopicon

[Run]
Filename: "{code:Programma|launcher.py}"; Parameters: "{code:Parametri|launcher.py}"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent; Check: PuoPartire

[UninstallDelete]
Type: filesandordirs; Name: "{app}\venv"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files; Name: "{app}\installa_dipendenze.log"
Type: files; Name: "{app}\ultimo_risultato.txt"

[Code]
var
  PaginaDownload: TDownloadWizardPage;
  PythonCercato, TaskRegolati, DipendenzeFallite: Boolean;
  { Primo Python adatto trovato, e primo che ha già tutte le librerie. }
  PythonBase, PythonConLibrerie: String;

{ ---------------------------------------------------------------- }
{ RICERCA DI PYTHON }

function Riesce(const Programma, Argomenti: String): Boolean;
var
  Codice: Integer;
begin
  Result := Exec(Programma, Argomenti, ExpandConstant('{tmp}'), SW_HIDE,
    ewWaitUntilTerminated, Codice) and (Codice = 0);
end;

{ Da 3.10 a 3.14, 64 bit, con tkinter, e non un ambiente virtuale.
  La 3.15 resta fuori perché FAISS non ha ancora un pacchetto per Windows. }
function PythonAdatto(const Exe: String): Boolean;
begin
  Result := Riesce(Exe, '-I -c "import sys, sysconfig, tkinter, venv, ensurepip; ' +
    'sys.exit(not ((3, 10) <= sys.version_info[:2] <= (3, 14) ' +
    'and sysconfig.get_platform() == ''win-amd64'' ' +
    'and sys.prefix == sys.base_prefix))"');
end;

function HaLibrerie(const Exe: String): Boolean;
begin
  Result := Riesce(Exe, '-c "import sys; from importlib.util import find_spec as f; ' +
    'sys.exit(not all(map(f, (''torch'', ''open_clip'', ''faiss'', ''numpy'', ''PIL'', ''safetensors''))))"');
end;

procedure ValutaPython(const Exe: String; Visti: TStringList);
begin
  { Il python.exe in WindowsApps è un segnaposto che apre il Microsoft Store. }
  if (Exe = '') or (Pos('\windowsapps\', Lowercase(Exe)) > 0) or
     (Visti.IndexOf(Lowercase(Exe)) >= 0) or not FileExists(Exe) then
    Exit;
  Visti.Add(Lowercase(Exe));
  if not PythonAdatto(Exe) then
    Exit;
  Log('Python adatto: ' + Exe);
  if PythonBase = '' then
    PythonBase := Exe;
  if (PythonConLibrerie = '') and HaLibrerie(Exe) then
  begin
    Log('Ha già tutte le librerie: ' + Exe);
    PythonConLibrerie := Exe;
  end;
end;

procedure CercaPython;
var
  Visti: TStringList;
  Versioni: TArrayOfString;
  I, P: Integer;
  Percorso, Voce, Chiave: String;
begin
  if PythonCercato then
    Exit;
  PythonCercato := True;
  PythonBase := '';
  PythonConLibrerie := '';
  Visti := TStringList.Create;
  try
    Versioni := ['3.13', '3.12', '3.11', '3.14', '3.10'];
    for I := 0 to GetArrayLength(Versioni) - 1 do
    begin
      Chiave := 'Software\Python\PythonCore\' + Versioni[I] + '\InstallPath';
      if RegQueryStringValue(HKCU, Chiave, 'ExecutablePath', Voce) then
        ValutaPython(Voce, Visti);
      if RegQueryStringValue(HKLM, Chiave, 'ExecutablePath', Voce) then
        ValutaPython(Voce, Visti);
    end;

    Percorso := GetEnv('PATH') + ';';
    while Percorso <> '' do
    begin
      P := Pos(';', Percorso);
      Voce := Trim(Copy(Percorso, 1, P - 1));
      Delete(Percorso, 1, P);
      StringChangeEx(Voce, '"', '', True);
      if Voce <> '' then
        ValutaPython(AddBackslash(Voce) + 'python.exe', Visti);
    end;
  finally
    Visti.Free;
  end;
end;

{ L'ambiente creato da Setup c'è, è completo e il suo Python parte ancora. }
function VenvPronto: Boolean;
var
  Cartella: String;
begin
  Cartella := ExpandConstant('{app}\venv');
  Result := FileExists(Cartella + '\.completo') and
    Riesce(Cartella + '\Scripts\python.exe', '-c pass');
end;

{ ---------------------------------------------------------------- }
{ COLLEGAMENTI }

{ pythonw.exe da usare, vuoto se sul PC non c'è un Python adatto. }
function TrovaPythonw: String;
var
  Cartella: String;
begin
  CercaPython;
  Result := '';
  if VenvPronto then
    Cartella := ExpandConstant('{app}\venv\Scripts\')
  else if PythonConLibrerie <> '' then
    Cartella := ExtractFilePath(PythonConLibrerie)
  else if PythonBase <> '' then
    Cartella := ExtractFilePath(PythonBase)
  else
    Exit;
  Result := Cartella + 'pythonw.exe';
  if not FileExists(Result) then
    Result := Cartella + 'python.exe';
end;

{ Programma e Parametri formano il comando che avvia lo script indicato.
  Senza Python il collegamento punta allo script, partirà quando verrà installato. }
function Programma(Script: String): String;
begin
  Result := TrovaPythonw;
  if Result = '' then
    Result := ExpandConstant('{app}\') + Script;
end;

function Parametri(Script: String): String;
begin
  Result := '';
  if TrovaPythonw <> '' then
    Result := '"' + ExpandConstant('{app}\') + Script + '"';
end;

function PuoPartire: Boolean;
begin
  CercaPython;
  Result := VenvPronto or (PythonConLibrerie <> '');
end;

{ ---------------------------------------------------------------- }
{ PAGINE }

procedure InitializeWizard;
begin
  PaginaDownload := CreateDownloadPage(SetupMessage(msgWizardPreparing),
    'Scarico i componenti che mancano su questo PC.', nil);
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID <> wpSelectTasks) or TaskRegolati then
    Exit;
  TaskRegolati := True;
  CercaPython;
  if (ExpandConstant('{param:TASKS}{param:MERGETASKS}') <> '') or VenvPronto then
    Exit;
  { Senza driver NVIDIA la versione CUDA sarebbe solo un download più grande. }
  if not FileExists(ExpandConstant('{sys}\nvidia-smi.exe')) then
    WizardSelectTasks('dipendenze\cpu');
  { Librerie già presenti nel Python di sistema, scaricarle di nuovo è inutile, ma resta possibile spuntando la casella. }
  if PythonConLibrerie <> '' then
    WizardSelectTasks('!dipendenze');
end;

function CartellaVecchiaVersione: Boolean;
var
  Vecchia: String;
begin
  Result := RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\' +
    '{{#VecchioId}}_is1', 'InstallLocation', Vecchia) and
    (CompareText(RemoveBackslashUnlessRoot(Vecchia),
      RemoveBackslashUnlessRoot(WizardDirValue)) = 0);
end;

const
  MessaggioCartella = 'In questa cartella c''è già la versione precedente di ImgToolkit, ' +
    'che verrebbe sovrascritta. Scegli un''altra cartella.';

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and CartellaVecchiaVersione then
  begin
    SuppressibleMsgBox(MessaggioCartella, mbError, MB_OK, IDOK);
    Result := False;
    Exit;
  end;
  if (CurPageID <> wpSelectTasks) or WizardIsTaskSelected('dipendenze') or PuoPartire then
    Exit;
  Result := SuppressibleMsgBox(
    'Su questo PC mancano le librerie necessarie a {#MyAppName}: senza, gli strumenti ' +
    'non si avviano.' + #13#10#13#10 + 'Continuare senza installare le dipendenze?',
    mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDYES) = IDYES;
end;

function VcMancante: Boolean;
var
  Versione: Int64;
begin
  { Con una versione più vecchia della 14.40 PyTorch può bloccarsi all'avvio. }
  Result := not GetPackedVersion(ExpandConstant('{sys}\msvcp140.dll'), Versione) or
    (ComparePackedVersion(Versione, PackVersionComponents(14, 40, 0, 0)) < 0);
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo,
  MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
var
  Righe: String;
begin
  CercaPython;
  if WizardIsTaskSelected('dipendenze') then
  begin
    if PythonBase <> '' then
      Righe := Space + 'Python: ' + PythonBase
    else
      Righe := Space + 'Python {#PythonVersione}: verrà scaricato da python.org e installato';
    if VcMancante then
      Righe := Righe + NewLine + Space +
        'Microsoft Visual C++: verrà scaricato e installato (chiede una conferma)';
    Righe := Righe + NewLine + Space + 'Librerie: in ' + ExpandConstant('{app}\venv');
  end
  else if VenvPronto then
    Righe := Space + 'già installate in ' + ExpandConstant('{app}\venv')
  else if PythonConLibrerie <> '' then
    Righe := Space + 'già presenti in ' + PythonConLibrerie
  else
    Righe := Space + 'NON presenti: gli strumenti non si avvieranno';

  Result := MemoDirInfo;
  if MemoTasksInfo <> '' then
    Result := Result + NewLine + NewLine + MemoTasksInfo;
  Result := Result + NewLine + NewLine + 'Dipendenze:' + NewLine + Righe;
end;

{ ---------------------------------------------------------------- }
{ COMPONENTI DI SISTEMA: PYTHON E VISUAL C++ }

function InstallaComponente(const Nome, NomeFile, Argomenti: String): String;
var
  Codice: Integer;
begin
  Result := '';
  if not Exec(ExpandConstant('{tmp}\') + NomeFile, Argomenti, '', SW_SHOWNORMAL,
     ewWaitUntilTerminated, Codice) then
    Result := 'Impossibile avviare l''installazione di ' + Nome + ': ' + SysErrorMessage(Codice)
  { 3010, riuscita, ma Windows consiglia un riavvio. }
  else if (Codice <> 0) and (Codice <> 3010) then
    Result := 'L''installazione di ' + Nome + ' non è riuscita (codice ' + IntToStr(Codice) + ').';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ServePython, ServeVc: Boolean;
  Modo: String;
  PercorsiLunghi: Cardinal;
begin
  Result := '';
  if CartellaVecchiaVersione then
    Result := MessaggioCartella;
  if (Result <> '') or not WizardIsTaskSelected('dipendenze') then
    Exit;

  if not RegQueryDWordValue(HKLM, 'SYSTEM\CurrentControlSet\Control\FileSystem',
     'LongPathsEnabled', PercorsiLunghi) then
    PercorsiLunghi := 0;
  if (PercorsiLunghi = 0) and (Length(ExpandConstant('{app}')) > {#MaxCartella}) then
  begin
    Result := 'Il percorso di installazione è troppo lungo per PyTorch: scegline uno ' +
      'sotto i {#MaxCartella} caratteri.';
    Exit;
  end;

  CercaPython;
  ServePython := PythonBase = '';
  ServeVc := VcMancante;
  if not ServePython and not ServeVc then
    Exit;

  PaginaDownload.Clear;
  if ServePython then
    PaginaDownload.Add('{#PythonUrl}', 'python-setup.exe', '{#PythonSha256}');
  if ServeVc then
    PaginaDownload.Add('{#VcUrl}', 'vc_redist.x64.exe', '{#VcSha256}');
  PaginaDownload.Show;
  try
    try
      PaginaDownload.Download;
    except
      if PaginaDownload.AbortedByUser then
        Result := 'Download annullato.'
      else
        Result := 'Download non riuscito: ' + GetExceptionMessage + #13#10#13#10 +
          'Controlla la connessione a Internet, oppure torna indietro e togli la spunta ' +
          'alle dipendenze.';
    end;
  finally
    PaginaDownload.Hide;
  end;
  if Result <> '' then
    Exit;

  if WizardSilent then
    Modo := '/quiet '
  else
    Modo := '/passive ';

  if ServeVc then
  begin
    Result := InstallaComponente('Microsoft Visual C++', 'vc_redist.x64.exe',
      '/install ' + Modo + '/norestart');
    if Result <> '' then
      Exit;
  end;

  if ServePython then
  begin
    { Solo per l'utente corrente, senza toccare PATH e associazioni dei file. }
    Result := InstallaComponente('Python', 'python-setup.exe', Modo +
      'InstallAllUsers=0 Include_launcher=0 InstallLauncherAllUsers=0 Include_test=0 ' +
      'Include_doc=0 Shortcuts=0 AssociateFiles=0 PrependPath=0');
    if Result <> '' then
      Exit;
    PythonCercato := False;
    CercaPython;
    if PythonBase = '' then
      Result := 'Python è stato installato ma non risulta utilizzabile. Riavvia il PC e ' +
        'rilancia questo Setup.';
  end;
end;

{ ---------------------------------------------------------------- }
{ LIBRERIE }

procedure InstallaDipendenze;
var
  Argomenti, Stato: String;
  Codice, Finestra: Integer;
begin
  if not WizardIsTaskSelected('dipendenze') then
    Exit;
  CercaPython;

  Argomenti := '-I "' + ExpandConstant('{app}\installa_dipendenze.py') + '" "' +
    ExpandConstant('{app}') + '"';
  if WizardIsTaskSelected('dipendenze\cpu') then
    Argomenti := Argomenti + ' --variante cpu';
  if WizardSilent then
    Finestra := SW_HIDE
  else
  begin
    Finestra := SW_SHOWNORMAL;
    Argomenti := Argomenti + ' --pausa';
  end;

  Stato := WizardForm.StatusLabel.Caption;
  WizardForm.StatusLabel.Caption :=
    'Installo le dipendenze: può richiedere parecchi minuti, segui la finestra nera.';
  DipendenzeFallite := not Exec(PythonBase, Argomenti, ExpandConstant('{app}'), Finestra,
    ewWaitUntilTerminated, Codice) or (Codice <> 0);
  WizardForm.StatusLabel.Caption := Stato;

  if DipendenzeFallite then
  begin
    Log('Installazione delle dipendenze non riuscita, codice ' + IntToStr(Codice));
    SuppressibleMsgBox('Le dipendenze non sono state installate del tutto.' + #13#10#13#10 +
      'Controlla la connessione e rilancia questo Setup: riprende da dove era arrivato.' + #13#10#13#10 +
      'I dettagli sono in:' + #13#10 +
      ExpandConstant('{app}\installa_dipendenze.log'), mbError, MB_OK, IDOK);
  end;
end;

{ In modalità silenziosa è l'unico modo per sapere che le dipendenze mancano. }
function GetCustomSetupExitCode: Integer;
begin
  Result := 0;
  if DipendenzeFallite then
    Result := 100;
end;

{ ---------------------------------------------------------------- }
{ DISINSTALLAZIONE }

{ Windows non lascia aprire in scrittura un programma in esecuzione. }
function InUso(const Exe: String): Boolean;
var
  Prova: TFileStream;
begin
  Result := False;
  if not FileExists(Exe) then
    Exit;
  try
    Prova := TFileStream.Create(Exe, fmOpenReadWrite or fmShareDenyNone);
    Prova.Free;
  except
    Result := True;
  end;
end;

{ Con l'app aperta, parte dei file resterebbe sul disco. }
function VenvInUso: Boolean;
begin
  Result := InUso(ExpandConstant('{app}\venv\Scripts\pythonw.exe')) or
    InUso(ExpandConstant('{app}\venv\Scripts\python.exe'));
end;

function InitializeUninstall: Boolean;
begin
  Result := True;
  while Result and VenvInUso do
    Result := SuppressibleMsgBox('{#MyAppName} è ancora aperto. Chiudi tutte le sue finestre ' +
      'e premi Riprova.', mbError, MB_RETRYCANCEL, IDCANCEL) = IDRETRY;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Modelli: String;
begin
  if CurUninstallStep <> usUninstall then
    Exit;
  Modelli := ExpandConstant('{app}\models');
  if DirExists(Modelli + '\hub') and (SuppressibleMsgBox(
     'Eliminare anche il modello CLIP scaricato (circa 600 MB)?', mbConfirmation,
     MB_YESNO, IDNO) = IDYES) then
    DelTree(Modelli, True, True, True);
end;
