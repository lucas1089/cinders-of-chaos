@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Opens the map editor of the map editor download (CindersOfChaos-MapEditor.zip, README.txt) on the game's map in
rem world\, or on the .otbm given as the first argument. The editor cannot open a map from the command line, so this
rem file:
rem   - presets the editor's settings (map-editor-settings.ps1): the 10.98 client folder = client\ of this folder,
rem     the map first in "Recent maps", our area generator as the script of Tools > Lua Scripts
rem   - puts the map's path on the clipboard and starts the editor; click the map under "Recent maps" (or File > Open
rem     and paste the path).
rem The whole game's zip has its own open-map-editor.bat (tools/windows/package/), which reads the server folder.
set "ED=%~dp0"
if "%ED:~-1%"=="\" set "ED=%ED:~0,-1%"
set "EXE="
rem our build (Cinders Map Editor, O388), else the one program of the folder that is not the updater
if exist "%ED%\CindersMapEditor.exe" set "EXE=%ED%\CindersMapEditor.exe"
if not defined EXE for %%F in ("%ED%\*.exe") do call :pickexe "%%~fF"
if not defined EXE goto :noeditor
for %%F in ("%EXE%") do set "EXENAME=%%~nxF"
if not exist "%ED%\client\Tibia.spr" goto :noclient
set "MAP="
if not "%~1"=="" if exist "%~1" set "MAP=%~f1"
if not "%~1"=="" if not defined MAP goto :nofile
for %%F in ("%ED%\world\*.otbm") do if not defined MAP set "MAP=%%~fF"
if not defined MAP goto :nomap

rem an open editor writes its settings back when it closes: preset them only while it is closed
tasklist /FI "IMAGENAME eq %EXENAME%" 2>nul | find /i "%EXENAME%" >nul
if not errorlevel 1 goto :running
powershell -NoProfile -ExecutionPolicy Bypass -File "%ED%\map-editor-settings.ps1" -Package "%ED%" -Editor "%ED%" -Map "%MAP%"
if errorlevel 1 echo The settings could not be preset: choose the folder client for 10.98 once (README.txt).
<nul set /p "=%MAP%" | clip
start "" /D "%ED%" "%EXE%"
echo The map editor starts. Open the map:
echo   %MAP%
echo under "Recent maps" on its start window (or File ^> Open and paste: the path is on the clipboard).
echo Client: 10.98 (client\). Our generator: Tools ^> Lua Scripts, "Custom Lua script" (cinders\README.txt).
timeout /t 15 >nul
exit /b 0

:running
<nul set /p "=%MAP%" | clip
echo The map editor is already open. Open the map with File ^> Open and paste the path (it is on the clipboard):
echo   %MAP%
goto :end
:noeditor
echo The map editor is missing: there is no program in
echo   %ED%
echo Extract the whole zip again (README.txt).
goto :end
:noclient
echo No client files found: %ED%\client\Tibia.spr is missing. Extract the whole zip.
goto :end
:nofile
echo The file %~1 does not exist.
goto :end
:nomap
echo No map found: there is no .otbm in %ED%\world.
:end
pause
exit /b 1

:pickexe
if defined EXE exit /b 0
echo %~n1| find /i "updater" >nul && exit /b 0
set "EXE=%~1"
exit /b 0
