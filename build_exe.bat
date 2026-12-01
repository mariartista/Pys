@echo off
REM PyS — build Windows EXE with Flet. MUST run on a Windows PC.
REM Output: build\windows\x64\runner\Release\PyS.exe
cd /d %~dp0
if not exist .venv\Scripts\flet.exe (
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
)
.venv\Scripts\flet build windows --project PyS --product "PyS" --org dev.pys --description "PyS - like Scratch, with Python output"
dir build\windows\x64\runner\Release\PyS.exe
