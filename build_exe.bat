@echo off
setlocal
cd /d "%~dp0"

rem 1) regenerate shortcut_manager.pyw from src\ (syntax check included)
set "NOPAUSE=1"
call build.bat
if errorlevel 1 goto fail

set "PY="
py -3 -V >nul 2>&1 && set "PY=py -3"
if not defined PY python -V >nul 2>&1 && set "PY=python"
if not defined PY (
    echo ERROR: Python not found.
    goto fail
)

if not exist "core.zip" (
    echo NOTE: core.zip not found next to this file. The exe will NOT contain the sing-box core;
    echo       the app will ask to download it on first use. To bundle it, put the official
    echo       sing-box-1.14.4-windows-amd64.zip here, renamed to core.zip, and run this again.
)

rem 2) tools: PyInstaller + optional cryptography (encrypted backups)
%PY% -m pip install --upgrade pyinstaller cryptography
if errorlevel 1 (
    echo ERROR: pip install failed. Check your internet / mirror, then run again.
    goto fail
)

rem 3) build
%PY% -m PyInstaller --noconfirm --clean shortcut_manager.spec
if errorlevel 1 goto fail

echo.
echo Done: dist\AppRoute.exe
echo Data is kept in %%LOCALAPPDATA%%\AppRoute
set "NOPAUSE="
pause
exit /b 0

:fail
echo.
echo EXE BUILD FAILED.
set "NOPAUSE="
pause
exit /b 1
