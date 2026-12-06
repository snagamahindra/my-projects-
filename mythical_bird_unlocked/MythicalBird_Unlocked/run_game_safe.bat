@echo off
REM Starts the game with conservative graphics (720p windowed, no shadows, low effects, no anti-aliasing).
REM Use this if the normal launcher is slow, black, or crashes. Your saves are not affected.
cd /d "%~dp0"
call run_game.bat --safe-mode %*
