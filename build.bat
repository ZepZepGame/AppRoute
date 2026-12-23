@echo off
setlocal
cd /d "%~dp0"
set "OUT=shortcut_manager.pyw"
set "NEW=shortcut_manager.build.tmp"
set "PART=shortcut_manager.build2.tmp"

if not exist "src\parts.txt" (
    echo ERROR: src\parts.txt not found.
    goto fail
)

type nul > "%NEW%"
for /f "usebackq delims=" %%F in ("src\parts.txt") do (
    if not exist "src\%%F" (
        echo ERROR: missing part src\%%F
        goto fail
    )
    copy /b "%NEW%"+"src\%%F" "%PART%" >nul || goto fail
    move /y "%PART%" "%NEW%" >nul || goto fail
)

set "PY="
py -3 -V >nul 2>&1 && set "PY=py -3"
if not defined PY python -V >nul 2>&1 && set "PY=python"
if not defined PY (
    echo WARNING: Python not found, syntax check skipped.
    goto install
)
%PY% -c "import sys; compile(open(sys.argv[1],'rb').read(), 'shortcut_manager.pyw', 'exec')" "%NEW%"
if errorlevel 1 (
    echo ERROR: syntax error. %OUT% was NOT changed.
    goto fail
)

:install
if not exist "%OUT%" goto replace
fc /b "%OUT%" "%NEW%" >nul
if not errorlevel 1 (
    del "%NEW%"
    echo %OUT% is already up to date.
    goto done
)
if not exist "shortcut_manager.orig.bak" copy /y "%OUT%" "shortcut_manager.orig.bak" >nul
copy /y "%OUT%" "%OUT%.bak" >nul || goto fail

:replace
move /y "%NEW%" "%OUT%" >nul || goto fail
echo OK: %OUT% built.

:done
if not defined NOPAUSE pause
exit /b 0

:fail
if exist "%NEW%" del "%NEW%"
if exist "%PART%" del "%PART%"
echo BUILD FAILED.
if not defined NOPAUSE pause
exit /b 1
