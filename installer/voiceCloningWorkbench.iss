; Installer for Voice Cloning Workbench, as Active Control Beam & Plate's. Built with Inno Setup 6:
;
;     ISCC.exe installer\voiceCloningWorkbench.iss
;
; It expects dist\VoiceCloningWorkbench\ to exist - run tools\buildBundle.py
; first. The version and names are passed in by tools\buildInstaller.py so
; that they can never disagree with appConfig; the defaults below are only
; what a bare ISCC run would use.
;
; Per user, and for a reason beyond avoiding an administrator prompt: the app
; installs PyTorch and its voice models into its own Python, in the folder it
; is installed to, while it runs. Under LOCALAPPDATA\Programs that folder is
; the user's own; under Program Files, pip could not write to it.
;
; Saved as UTF-8 with a byte order mark, which is how Inno Setup knows to read
; the French below as UTF-8.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef AppName
  #define AppName "Voice Cloning Workbench"
#endif
#ifndef ExeName
  #define ExeName "VoiceCloningWorkbench.exe"
#endif
#ifndef BundleName
  #define BundleName "VoiceCloningWorkbench"
#endif
#ifndef AppUrl
  #define AppUrl "https://github.com/Charette-AI-Group/voiceCloningWorkbench"
#endif
#ifndef Publisher
  #define Publisher "Charette AI Group, LLC"
#endif
#ifndef WindowTitle
  #define WindowTitle AppName
#endif
#ifndef AppUserModelId
  #define AppUserModelId "Charette-AI-Group.VoiceCloningWorkbench"
#endif

#define BundleDir "..\dist\" + BundleName
#define SitePackages "{app}\python\Lib\site-packages"

[Setup]
; Fixed for the life of the application: this is what lets an upgrade replace
; an install rather than sit beside it, and what the uninstaller is found by.
AppId={{2F7482D4-84CF-4350-A075-F98EBEA8B980}
AppName={#AppName}
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}
AppPublisher={#Publisher}
AppPublisherURL={#AppUrl}
AppSupportURL={#AppUrl}
AppUpdatesURL={#AppUrl}/releases
DefaultDirName={autopf}\{#BundleName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
SetupIconFile=..\src\voiceCloningWorkBench\resources\voiceCloningWorkBench.ico
UninstallDisplayIcon={app}\{#ExeName}
UninstallDisplayName={#AppName}
OutputDir=..\dist
OutputBaseFilename=voiceCloningWorkbenchSetup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Per user, so no UAC prompt, and {autopf} is LOCALAPPDATA\Programs: see the top.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
; Setup speaks the language Windows does, as the app does.
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
english.AppRunning=%1 appears to be running.%n%nClose it before continuing, or setup cannot replace its files.%n%nContinue anyway?
french.AppRunning=%1 semble être ouvert.%n%nFermez-le avant de continuer, sinon l'installation ne pourra pas remplacer ses fichiers.%n%nContinuer quand même  ?

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; An upgrade replaces the app, Qt and pip rather than laying them over the old
; ones: pip knows a package by its .dist-info folder, and two of them for one
; package leave it unsure which is installed. What the user installed since -
; PyTorch and the voice models - stays.
Type: filesandordirs; Name: "{#SitePackages}\voiceCloningWorkBench"
Type: filesandordirs; Name: "{#SitePackages}\voice_cloning_work_bench-*.dist-info"
Type: filesandordirs; Name: "{#SitePackages}\PySide6"
Type: filesandordirs; Name: "{#SitePackages}\pyside6*.dist-info"
Type: filesandordirs; Name: "{#SitePackages}\shiboken6"
Type: filesandordirs; Name: "{#SitePackages}\shiboken6*.dist-info"
Type: filesandordirs; Name: "{#SitePackages}\pip"
Type: filesandordirs; Name: "{#SitePackages}\pip-*.dist-info"

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
; The taskbar ID the app gives its windows, so they group under this shortcut
; and a pinned button starts the app rather than a bare pythonw.exe.
Name: "{group}\{#AppName}"; Filename: "{app}\{#ExeName}"; AppUserModelID: "{#AppUserModelId}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#ExeName}"; AppUserModelID: "{#AppUserModelId}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; The whole private Python, with what was installed into it since: PyTorch and
; the voice models' libraries come to several gigabytes. Deliberately not the
; recordings, voices and model downloads in Documents, nor the settings under
; APPDATA, which a reinstall - the commonest reason to uninstall - would want back.
Type: filesandordirs; Name: "{app}\python"

[Code]
{ A running copy holds its own files open, so replacing them mid-upgrade
  fails with a message about a file in use that says nothing about why. Ask
  first instead, in words that name the application. The main window's title
  is appConfig.windowTitle, passed in as WindowTitle.

  SuppressibleMsgBox, not MsgBox: a plain MsgBox still appears under
  /SUPPRESSMSGBOXES and would hang a silent install. Silently, the answer is
  No - abort cleanly rather than fail halfway on a file in use. }
function InitializeSetup(): Boolean;
var
  WindowHandle: HWND;
begin
  Result := True;
  WindowHandle := FindWindowByWindowName('{#WindowTitle}');
  if WindowHandle <> 0 then
    Result := SuppressibleMsgBox(
      FmtMessage(CustomMessage('AppRunning'), ['{#AppName}']),
      mbConfirmation, MB_YESNO, IDNO) = IDYES;
end;
