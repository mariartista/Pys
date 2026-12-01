"""Tests for the PyS v1.0 Windows installer track.

Checks installer/pys.iss (Inno Setup script) and
installer/build-exe-v1.yml (the new EXE workflow reference file).
Run from the repo root: python tests/test_installer.py
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ISS = REPO / "installer" / "pys.iss"
WORKFLOW = REPO / "installer" / "build-exe-v1.yml"


def read(path):
    assert path.is_file(), f"missing file: {path}"
    return path.read_text(encoding="utf-8")


def test_iss_exists_and_app_identity():
    text = read(ISS)
    assert re.search(r"^AppName=PyS\s*$", text, re.M), "AppName must be PyS"
    assert re.search(r"^AppVersion=1\.0\.0\s*$", text, re.M), "AppVersion must be 1.0.0"
    assert "AppPublisher=PyS" in text
    assert r"DefaultDirName={autopf}\PyS" in text
    assert "DefaultGroupName=PyS" in text
    assert "PrivilegesRequired=admin" in text
    assert "WizardStyle=modern" in text
    assert "ArchitecturesAllowed=x64" in text
    assert "ArchitecturesInstallIn64BitMode=x64" in text
    assert "Compression=lzma2" in text
    assert "SolidCompression=yes" in text


def test_iss_installs_flet_build_output():
    text = read(ISS)
    # Source paths are relative to the script directory (installer/),
    # so ..\build\windows is the repo's Flet Windows build output.
    assert r"..\build\windows\*" in text, "must install from ..\\build\\windows"
    assert "recursesubdirs" in text
    assert "createallsubdirs" in text
    assert 'DestDir: "{app}"' in text


def test_iss_vc_redist():
    text = read(ISS)
    # Bundled redistributable, staged in {tmp} and removed after install.
    assert 'Source: "vc_redist.x64.exe"' in text
    assert 'DestDir: "{tmp}"' in text
    assert "deleteafterinstall" in text
    # Silent install guarded by the registry check.
    assert '"/install /quiet /norestart"' in text
    assert "Check: NeedsVCRedist" in text
    assert "NeedsVCRedist" in text
    # Registry check: VC++ 2015-2022 x64 runtime, Installed DWORD == 1.
    assert r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" in text
    assert "RegQueryDWordValue" in text
    assert "'Installed'" in text
    # Exit code 3010 (reboot needed) must be treated as success, not failure.
    assert "3010" in text
    assert "RestartIfNeededByRun=no" in text


def test_iss_shortcuts():
    text = read(ISS)
    assert 'Name: "{autodesktop}\\PyS"; Filename: "{app}\\PyS.exe"' in text, \
        "Desktop shortcut PyS -> {app}\\PyS.exe"
    assert 'Name: "{group}\\PyS"; Filename: "{app}\\PyS.exe"' in text, \
        "Start menu shortcut PyS -> {app}\\PyS.exe"
    assert 'Name: "{group}\\Uninstall PyS"; Filename: "{uninstallexe}"' in text, \
        "Start menu uninstall shortcut"


def test_iss_output():
    text = read(ISS)
    assert re.search(r"^OutputDir=build\s*$", text, re.M), \
        "OutputDir must be build (installer/build/)"
    assert "OutputBaseFilename=PyS-Setup-1.0.0" in text


def test_workflow_installer_steps():
    text = read(WORKFLOW)
    assert "iscc installer/pys.iss" in text, "workflow must run iscc on installer/pys.iss"
    assert "vc_redist.x64.exe" in text, "workflow must download the VC++ redistributable"
    assert "https://aka.ms/vs/17/release/vc_redist.x64.exe" in text
    assert "choco install innosetup" in text, "workflow must install Inno Setup via choco"


def test_workflow_publishes_setup_exe_not_zip():
    text = read(WORKFLOW)
    assert "installer/build/PyS-Setup-1.0.0.exe" in text, \
        "workflow must upload/publish installer/build/PyS-Setup-1.0.0.exe"
    assert "PyS-windows.zip" not in text, "workflow must no longer publish the zip"
    assert "Compress-Archive" not in text, "workflow must no longer zip the build"
    assert 'gh release create "exe-${{ github.run_number }}" installer/build/PyS-Setup-1.0.0.exe' in text


def test_workflow_keeps_base_steps():
    text = read(WORKFLOW)
    assert "permissions:" in text and "contents: write" in text
    assert "workflow_dispatch:" in text
    assert "actions/checkout@v4" in text
    assert 'python-version: "3.12"' in text
    assert 'flutter-version: "3.47.9"' in text
    assert "pip install -r requirements.txt" in text
    assert "python tests/test_codegen.py" in text
    assert "cp requirements-android.txt requirements.txt" in text
    assert "flet build windows" in text


TESTS = [
    test_iss_exists_and_app_identity,
    test_iss_installs_flet_build_output,
    test_iss_vc_redist,
    test_iss_shortcuts,
    test_iss_output,
    test_workflow_installer_steps,
    test_workflow_publishes_setup_exe_not_zip,
    test_workflow_keeps_base_steps,
]


def main():
    failures = 0
    for fn in TESTS:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {fn.__name__}: {e}")
    print(f"{len(TESTS) - failures}/{len(TESTS)} installer tests passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
