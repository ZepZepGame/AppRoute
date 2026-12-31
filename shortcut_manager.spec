# -*- mode: python ; coding: utf-8 -*-
# Build with build_exe.bat (it first runs build.bat to regenerate shortcut_manager.pyw from src\).
# Optional files next to this spec:
#   core.zip         official sing-box 1.14.11 Windows zip (bundled into the exe; sing-box is GPL-3.0). Without it the
#                    app asks to download the core on first use (needs GitHub / a mirror).
#   xray.zip         official Xray-windows-64.zip 26.12.22, renamed (MPL-2.0); optional, same idea as core.zip.
#   sm-tor.exe       our Tor client, built from core_tor\ by build_exe.bat.
#   (The Psiphon core is NOT bundled; the app downloads it only if the user asks.)
#   psiphon.config   your own Psiphon config (bundled into the exe; anyone who has the exe can extract it).
#                    It is not in the .gitignore allow-list, so it never goes into git.
#   app.ico          icon of the exe.
#   version_info.txt file version resource.
import os

opt = lambda name: os.path.join(SPECPATH, name) if os.path.isfile(os.path.join(SPECPATH, name)) else None

a = Analysis(['shortcut_manager.pyw'], pathex=[SPECPATH],
             datas=[(p, '.') for p in [opt('core.zip'), opt('xray.zip'), opt('sm-tor.exe'), opt(os.path.join('core_tor', 'geoip')), opt('psiphon.config')] if p],
             hiddenimports=['cryptography.hazmat.primitives.ciphers.aead', 'zxingcpp', 'segno', 'pypdf', 'xml.etree.ElementTree'],
             excludes=['numpy', 'matplotlib', 'PIL', 'scipy', 'pandas'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name='AppRoute', console=False, uac_admin=True, upx=False,
          icon=opt('app.ico'), version=opt('version_info.txt'))
