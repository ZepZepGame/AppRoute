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
    echo       sing-box-1.14.11-windows-amd64.zip here, renamed to core.zip, and run this again.
)

rem Xray core: if xray.zip is missing, copy the one the app already downloaded
set "XDL=%LOCALAPPDATA%\AppRoute\sm_data\core\dl\Xray-windows-64.zip"
if not exist "xray.zip" if exist "%XDL%" copy /y "%XDL%" "xray.zip" >nul
if not exist "xray.zip" echo NOTE: xray.zip not found. The exe will NOT contain the Xray core. Download it once inside the app, then run this again.


rem Tor client (our own code in core_tor\): build sm-tor.exe if Go is installed
where go >nul 2>&1
if errorlevel 1 (
    echo NOTE: Go not found. An existing sm-tor.exe is used if there is one.
) else (
    pushd core_tor
    go build -trimpath -o "..\sm-tor.exe" .
    if errorlevel 1 ( popd & goto fail )
    popd
)
if not exist "sm-tor.exe" echo NOTE: sm-tor.exe not found. The exe will NOT contain Tor.
if not exist "psiphon.config" echo NOTE: psiphon.config not found next to this file. The exe will NOT contain a Psiphon config.
if exist "psiphon.config" echo NOTE: psiphon.config WILL be inside the exe. Anyone who gets the exe can extract it.

rem 2) tools: PyInstaller + optional cryptography (encrypted backups)
%PY% -m pip install --upgrade pyinstaller cryptography pyyaml
if errorlevel 1 (
    echo ERROR: pip install failed. Check your internet / mirror, then run again.
    goto fail
)
rem optional QR code support; the app works without it
%PY% -m pip install --upgrade zxing-cpp segno
if errorlevel 1 echo NOTE: zxing-cpp / segno not installed. The exe will NOT have QR code support.
%PY% -m pip install --upgrade pypdf
if errorlevel 1 echo NOTE: pypdf not installed. The exe will NOT read PDF attachments.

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
