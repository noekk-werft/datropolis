@echo off
rem Builds dist\Datropolis.exe. Needs Python 3.12 or newer. PyInstaller goes into its own .venv folder.
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe python -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install --quiet --disable-pip-version-check -r build\requirements.txt || exit /b 1
.venv\Scripts\python -m unittest discover tests || exit /b 1
.venv\Scripts\python -m PyInstaller --noconfirm --clean --onefile --windowed --name Datropolis ^
  --icon "%CD%\build\icon.ico" --version-file "%CD%\build\version.txt" --add-data "%CD%\web;web" ^
  --exclude-module tkinter --exclude-module unittest --exclude-module pydoc ^
  --workpath build\work --specpath build\work --distpath dist datropolis.py || exit /b 1
echo Done: dist\Datropolis.exe
