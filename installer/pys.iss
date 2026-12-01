; PyS installer script (Inno Setup 6)
; Compiled from the repo root with: iscc installer/pys.iss
; Source paths below are relative to this script's directory (installer/).

[Setup]
AppId={{6429095A-17C9-4A51-830B-5589B41751D2}
AppName=PyS
AppVersion=1.0.0
AppPublisher=PyS
DefaultDirName={autopf}\PyS
DefaultGroupName=PyS
PrivilegesRequired=admin
WizardStyle=modern
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
; The VC++ redistributable returns exit code 3010 when a reboot is needed.
; [Run] entries ignore exit codes, so 3010 never fails the install, and
; this directive stops Setup prompting for a reboot at the end.
RestartIfNeededByRun=no
OutputDir=build
OutputBaseFilename=PyS-Setup-1.0.0

[Files]
; Everything produced by `flet build windows` (PyS.exe, flutter_windows.dll, data/).
; The workflow runs iscc from the repo root; this path is relative to the
; script directory, so ..\build\windows is the repo's build\windows folder.
Source: "..\build\windows\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; VC++ Redistributable 2022 x64, downloaded by the workflow into installer/
; before iscc runs. Extracted to {tmp} and deleted after install.
Source: "vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
; The app is launched with --enable-software-rendering: on older PCs the
; GPU/ANGLE path cannot paint the Flutter window (blank window), so the
; shortcuts force the software rasterizer. Harmless on newer PCs.
Name: "{autodesktop}\PyS"; Filename: "{app}\PyS.exe"; Parameters: "--enable-software-rendering"
Name: "{group}\PyS"; Filename: "{app}\PyS.exe"; Parameters: "--enable-software-rendering"
Name: "{group}\Uninstall PyS"; Filename: "{uninstallexe}"

[Run]
; Install the VC++ runtime silently, only when it is not already present.
; Exit code 3010 (reboot needed) is success: [Run] ignores exit codes, and
; RestartIfNeededByRun=no above suppresses any reboot prompt.
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Installing Microsoft Visual C++ Redistributable..."; Flags: waituntilterminated; Check: NeedsVCRedist

[Code]
function NeedsVCRedist: Boolean;
var
  Installed: Cardinal;
begin
  // VC++ 2015-2022 x64 runtime writes Installed=1 (DWORD) here when present.
  // In 64-bit install mode this reads the 64-bit registry view.
  Result := not RegQueryDWordValue(HKLM, 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64', 'Installed', Installed)
    or (Installed <> 1);
end;
