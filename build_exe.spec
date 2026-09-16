# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Peiro Atelier standalone Windows app.
# Build:  pyinstaller build_exe.spec

import sys
from pathlib import Path

block_cipher = None
root = Path(SPECPATH)

a = Analysis(
    ['peiro_app.py'],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / 'app' / 'static'), 'app/static'),
        (str(root / 'app' / 'templates'), 'app/templates'),
        (str(root / 'Footwear_Barcode_Data.xlsx'), '.'),
    ],
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'uvicorn.lifespan.off',
        'multipart',
        'email.mime.text',
        'app.main',
        'app.routers.products',
        'app.routers.stock',
        'app.routers.system',
        'app.routers.reports',
        'app.services.excel_service',
        'app.services.stock_service',
        'app.services.product_service',
        'app.services.settings_service',
        'openpyxl',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='PeiroAtelier',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # keep console so user sees "app is running"
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
