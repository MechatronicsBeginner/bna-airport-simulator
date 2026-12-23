@echo off
rem Unpacks the game on this computer the first time, then starts it.
rem The files arrive in pieces because Claude can send at most 25 MB per file.
setlocal
title BNA Airport Simulator, @VERSION@
set "HERE=%~dp0"
set "NAME=BNA Airport Simulator"
set "PLACE=%LOCALAPPDATA%\BNA Airport Simulator\@VERSION@"
set "TAR=%SystemRoot%\System32\tar.exe"

if exist "%PLACE%\ready.txt" goto start

echo Unpacking @VERSION@ of the airport simulator. This happens once and takes about a minute.
if not exist "%PLACE%" mkdir "%PLACE%" || goto failed
copy /b /y @PARTS@ "%PLACE%\game.zip" >nul || goto failed
for %%F in ("%PLACE%\game.zip") do if not "%%~zF"=="@SIZE@" goto incomplete
"%TAR%" -xf "%PLACE%\game.zip" -C "%PLACE%" || goto failed
del "%PLACE%\game.zip"
echo ready> "%PLACE%\ready.txt"

:start
start "" "%PLACE%\%NAME%.exe" -- "report=%HERE%Game report.txt"
exit /b 0

:incomplete
del "%PLACE%\game.zip"
echo.
echo Google Drive has not finished downloading the files yet. Please wait a minute, then double-click this file again.
pause
exit /b 1

:failed
echo.
echo The game could not be unpacked. Please tell Claude what the lines above say.
pause
exit /b 1
