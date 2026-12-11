# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for getsupernovae
# Compatible with PyInstaller 3.6+

block_cipher = None

# Ensure package data needed by Astroquery and Astropy are bundled.
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
extra_datas = (
    collect_data_files('astroquery')
    + collect_data_files('astropy', includes=['samp/data/astropy_icon.png'])
    + collect_data_files('customtkinter')
)
customtkinter_hiddenimports = collect_submodules('customtkinter')

a = Analysis(
    ['getsupernovae.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('locales', 'locales'),
        ('fonts', 'fonts'),
        ('sites.json', '.'),
        # include icons so PyInstaller can bundle them and the EXE can reference the .ico
        ('assets/icons', 'assets/icons'),
        ('assets/data/openngc', 'assets/data/openngc'),
    ] + extra_datas,
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'customtkinter',
        *customtkinter_hiddenimports,
        'astropy',
        'astropy.coordinates',
        'astropy.time',
        'astropy.units',
        'astropy.tests.runner',
        'astroquery',
        'astroquery.simbad',
        'astroquery.vizier',
        'pyvo.dal.exceptions',
        'bs4',
        'lxml',
        'lxml._elementpath',
        'reportlab',
        'reportlab.pdfgen',
        'reportlab.lib',
        'app.utils.skychart',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=['matplotlib.tests', 'numpy.tests', 'PIL.tests'],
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
    name='getsupernovae',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # No console window for GUI app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/icons/app_icon.ico',
)
