"""PyS core — library manager (pygame + 37 other libraries).

SIZE DECISION (documented): only the core (Flet + pygame + numpy + Pillow)
is bundled into the EXE/APK (~180-250 MB). The other 34 libraries are NOT
bundled; they install on demand from inside the app via pip. Bundling all
38 would push the binary to ~700 MB-1 GB for libraries most projects
never use.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys

# (display name, pip package, import name, category, bundled?)
LIBRARIES = [
    ("pygame", "pygame", "pygame", "game", True),
    ("numpy", "numpy", "numpy", "data", True),
    ("Pillow", "Pillow", "PIL", "graphics", True),
    ("requests", "requests", "requests", "web", False),
    ("opencv-python", "opencv-python", "cv2", "vision", False),
    ("matplotlib", "matplotlib", "matplotlib", "data", False),
    ("pandas", "pandas", "pandas", "data", False),
    ("scipy", "scipy", "scipy", "data", False),
    ("sympy", "sympy", "sympy", "data", False),
    ("arcade", "arcade", "arcade", "game", False),
    ("pyglet", "pyglet", "pyglet", "game", False),
    ("pyttsx3", "pyttsx3", "pyttsx3", "sound", False),
    ("gTTS", "gTTS", "gtts", "sound", False),
    ("pydub", "pydub", "pydub", "sound", False),
    ("SpeechRecognition", "SpeechRecognition", "speech_recognition", "sound", False),
    ("openpyxl", "openpyxl", "openpyxl", "data", False),
    ("python-docx", "python-docx", "docx", "files", False),
    ("pypdf", "pypdf", "pypdf", "files", False),
    ("beautifulsoup4", "beautifulsoup4", "bs4", "web", False),
    ("flask", "flask", "flask", "web", False),
    ("scikit-learn", "scikit-learn", "sklearn", "ai", False),
    ("plotly", "plotly", "plotly", "data", False),
    ("seaborn", "seaborn", "seaborn", "data", False),
    ("pyserial", "pyserial", "serial", "hardware", False),
    ("qrcode", "qrcode", "qrcode", "tools", False),
    ("colorama", "colorama", "colorama", "tools", False),
    ("rich", "rich", "rich", "tools", False),
    ("tqdm", "tqdm", "tqdm", "tools", False),
    ("pyautogui", "pyautogui", "pyautogui", "tools", False),
    ("keyboard", "keyboard", "keyboard", "tools", False),
    ("schedule", "schedule", "schedule", "tools", False),
    ("faker", "faker", "faker", "tools", False),
    ("pyperclip", "pyperclip", "pyperclip", "tools", False),
    ("psutil", "psutil", "psutil", "tools", False),
    ("pywin32", "pywin32", "win32api", "windows", False),
    ("mediapipe", "mediapipe", "mediapipe", "ai", False),
    ("customtkinter", "customtkinter", "customtkinter", "gui", False),
    ("ttkbootstrap", "ttkbootstrap", "ttkbootstrap", "gui", False),
]

assert len(LIBRARIES) == 38, f"expected 38 libraries, got {len(LIBRARIES)}"

BUNDLED = [lib for lib in LIBRARIES if lib[4]]
ON_DEMAND = [lib for lib in LIBRARIES if not lib[4]]


def is_installed(pip_name: str) -> bool:
    """True if the library's import name can be found."""
    for _display, pip, import_name, _cat, _bundled in LIBRARIES:
        if pip == pip_name:
            return importlib.util.find_spec(import_name) is not None
    return importlib.util.find_spec(pip_name) is not None


def get_status_all() -> list[dict]:
    return [
        {"name": display, "pip": pip, "category": cat,
         "bundled": bundled, "installed": is_installed(pip)}
        for display, pip, _imp, cat, bundled in LIBRARIES
    ]


def install(pip_name: str, on_progress=None) -> bool:
    """Install one library with pip. on_progress(line) gets live output.

    Returns True on success. Runs ``python -m pip install <pkg>``.
    """
    cmd = [sys.executable, "-m", "pip", "install", pip_name]
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1)
    except Exception as exc:  # noqa: BLE001 - report as failure
        if on_progress:
            on_progress(f"error: {exc}")
        return False
    assert proc.stdout is not None
    for line in proc.stdout:
        if on_progress:
            on_progress(line.rstrip())
    proc.wait()
    ok = proc.returncode == 0 and is_installed(pip_name)
    return ok
