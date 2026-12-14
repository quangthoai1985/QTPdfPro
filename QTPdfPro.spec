# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['run_qtpdfpro.py'],
    pathex=[],
    binaries=[],
    datas=[('qtpdfpro/ui/assets/app_icon.ico', 'qtpdfpro/ui/assets'), ('qtpdfpro/ui/assets/fonts', 'qtpdfpro/ui/assets/fonts'), ('qtpdfpro/ui/assets/icons', 'qtpdfpro/ui/assets/icons'), ('qtpdfpro/ui/assets/whats_new.json', 'qtpdfpro/ui/assets')],
    hiddenimports=['fontTools.ttLib.tables._n_a_m_e', 'fontTools.ttLib.tables.O_S_2f_2', 'fontTools.ttLib.tables._h_e_a_d'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'scipy', 'pymupdf.layout', 'pymupdf4llm'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='QTPdfPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['qtpdfpro/ui/assets/app_icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='QTPdfPro',
)
