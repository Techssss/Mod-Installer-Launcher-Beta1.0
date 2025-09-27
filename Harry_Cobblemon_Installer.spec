# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['D:\\Appp\\EXE\\installer.py'],
    pathex=[],
    binaries=[],
    datas=[('D:\\Appp\\EXE\\assets\\background.png', '.'), ('D:\\Appp\\EXE\\assets\\Harry Cobblemon.zip', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Harry_Cobblemon_Installer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=['vcruntime140.dll'],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['D:\\Appp\\EXE\\icon.ico'],
)
