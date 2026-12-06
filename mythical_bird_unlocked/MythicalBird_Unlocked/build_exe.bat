@echo off
REM Builds a Windows executable with PyInstaller (NOT yet tested on a real machine).
REM   build_exe.bat            -> dist\MythicalBird            (standard edition)
REM   build_exe.bat unlocked   -> dist\MythicalBird_Unlocked   (everything unlocked, 100,000,000 coins)
cd /d "%~dp0"
set NAME=MythicalBird
if /i "%1"=="unlocked" set NAME=MythicalBird_Unlocked
if not exist .venv\Scripts\python.exe (
    py -3 -m venv .venv 2>nul || python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
)
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --windowed --name %NAME% ^
  --collect-all panda3d --collect-all direct --hidden-import mythicalbird main.py
if /i "%1"=="unlocked" (
    echo unlocked> dist\%NAME%\edition.txt
) else (
    del dist\%NAME%\edition.txt 2>nul
)
echo.
echo Done. Run dist\%NAME%\%NAME%.exe
pause
