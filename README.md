# AppRoute

مدیر شورتکات و برنامه برای ویندوز، با امکان تعیین مسیر شبکه‌ی هر برنامه (بر پایه‌ی sing-box 1.14.4).

A Windows shortcut/app manager with per-program network routing, built on sing-box 1.14.4.

## Build

Requirements: Windows, Python 3. Running the app needs administrator rights.

1. `build.bat` joins the files in `src/` (order: `src/parts.txt`) into `shortcut_manager.pyw`.
2. `build_exe.bat` builds `dist\AppRoute.exe` with PyInstaller.

To bundle the core, download the official `sing-box-1.14.4-windows-amd64.zip`, rename it to `core.zip`
and place it next to `build_exe.bat`. sing-box is a separate project under GPL-3.0.

## Data

App data is stored locally and is not part of this repository.
