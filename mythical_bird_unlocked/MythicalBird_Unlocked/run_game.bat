@echo off
REM Mythical Bird launcher for Windows. Creates a private Python environment on first run.
REM Extra options are passed on, e.g.  run_game.bat --safe-mode
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo First run: creating a private Python environment and installing Panda3D ^(needs internet^)...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -r requirements.txt
)
.venv\Scripts\python.exe main.py %*
if errorlevel 1 pause
