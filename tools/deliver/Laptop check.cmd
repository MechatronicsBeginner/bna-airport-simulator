@echo off
rem Unpacks the BNA laptop check on this computer the first time, then starts it.
rem The files arrive in pieces because Claude can send at most 25 MB per file.
setlocal
title BNA laptop check
set "HERE=%~dp0"
set "PLACE=%LOCALAPPDATA%\BNA Airport Simulator\Laptop check"
set "TAR=%SystemRoot%\System32\tar.exe"

if not exist "%PLACE%" mkdir "%PLACE%"
if exist "%PLACE%\Laptop check.exe" if exist "%PLACE%\Laptop check.pck" goto start

echo Unpacking the laptop check. This happens once and takes a few seconds.
copy /b /y "%HERE%Files\check.1"+"%HERE%Files\check.2"+"%HERE%Files\check.3" "%PLACE%\check.zip" >nul || goto failed
"%TAR%" -xf "%PLACE%\check.zip" -C "%PLACE%" || goto failed
del "%PLACE%\check.zip"

:start
start "" "%PLACE%\Laptop check.exe" -- "--folder=%HERE%."
exit /b 0

:failed
echo.
echo The laptop check could not be unpacked. Please tell Claude what the lines above say.
pause
exit /b 1
