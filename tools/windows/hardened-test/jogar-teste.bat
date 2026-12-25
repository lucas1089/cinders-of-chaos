@echo off
rem Test build of the runtime protection (O1142): starts the game with a start ticket and no update, so the launcher never
rem puts the players' Chaos.exe back over the one under test.
cd /d "%~dp0"
set CHAOS_UPDATE_OFF=1
start "" "%~dp0CindersLauncher.exe" --play-local --dir "%~dp0."
