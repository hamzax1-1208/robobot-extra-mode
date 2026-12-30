@echo off
rem Builds the mod. Drag your game file onto this file, or put it into the folder "game" and start this file.
setlocal
title Kirby: Planet Robobot - Extra Mode
set "GAME="
if not "%~1"=="" set "GAME=%~f1"
pushd "%~dp0"
set "PYTHONUTF8=1"
set "DONE=1"
set "READY="

rem the newest Python on this computer that will do
set "TEST=import sys, sysconfig; sys.exit(sys.version_info[:2] not in ((3, 12), (3, 13), (3, 14), (3, 15)) or sysconfig.get_platform() != 'win-amd64')"
set "PY="
for %%P in ("py -3" "py -3.15" "py -3.14" "py -3.13" "py -3.12" "python") do if not defined PY %%~P -c "%TEST%" >nul 2>nul && set "PY=%%~P"
if not defined PY (
    echo This needs Python 3.12, 3.13, 3.14 or 3.15 for 64-bit x64, and it was not found on this computer.
    echo Get it from https://www.python.org/downloads/windows/ and start this file again.
)

rem the packages go into the folder "work", nothing else on the computer changes
set "RUN=work\python\Scripts\python.exe"
if defined PY (
    echo Getting ready, the first time this needs the internet ...
    "%RUN%" -c "" >nul 2>nul || %PY% -m venv --clear "work\python"
    "%RUN%" -m pip install --quiet --no-cache-dir --disable-pip-version-check -r requirements.txt && set "READY=1"
)
if defined PY if not defined READY (
    echo.
    echo The Python packages could not be installed, see above. Is this computer online?
    echo If a path is too long for Windows, move this folder to a shorter place, for example C:\ExtraMode.
)
if defined READY (
    if defined GAME ("%RUN%" build.py "%GAME%") else ("%RUN%" build.py)
) && set "DONE=0"
echo.
pause
popd
exit /b %DONE%
