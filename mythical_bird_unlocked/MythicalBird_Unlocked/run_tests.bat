@echo off
REM Runs the automated checks (no graphics card needed). Takes a couple of minutes.
cd /d "%~dp0"
py -3 -m tests.test_logic || python -m tests.test_logic
if errorlevel 1 pause & exit /b 1
py -3 -m tests.test_smoke || python -m tests.test_smoke
pause
