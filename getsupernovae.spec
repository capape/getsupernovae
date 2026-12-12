# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for getsupernovae
# Compatible with PyInstaller 3.6+

block_cipher = None

# Ensure package data needed by Astroquery and Astropy are bundled.
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
import os
import sys
from pathlib import Path

gtk_runtime_binaries = []
if sys.platform == 'win32':
    gtk_runtime_bin = os.environ.get('GTK_RUNTIME_BIN')
    if not gtk_runtime_bin:
        raise RuntimeError('GTK_RUNTIME_BIN must point to the GTK runtime bin directory')
    cairo_dll = Path(gtk_runtime_bin) / 'libcairo-2.dll'
    if not cairo_dll.is_file():
        raise FileNotFoundError(f'Cairo runtime DLL not found: {cairo_dll}')
    os.environ['PATH'] = gtk_runtime_bin + os.pathsep + os.environ.get('PATH', '')
    if hasattr(os, 'add_dll_directory'):
        gtk_runtime_path_handle = os.add_dll_directory(gtk_runtime_bin)
    gtk_runtime_binaries.append((str(cairo_dll), '.'))

extra_datas = (
    collect_data_files('astroquery')
    + collect_data_files('astropy', includes=['samp/data/astropy_icon.png'])
    + collect_data_files('customtkinter')
    + collect_data_files('cairosvg')
    + collect_data_files('svglib')
)
customtkinter_hiddenimports = collect_submodules('customtkinter')
cairosvg_hiddenimports = collect_submodules('cairosvg') + collect_submodules('cairocffi')
svglib_hiddenimports = collect_submodules('svglib')

a = Analysis(
    ['getsupernovae.py'],
    pathex=[],
    binaries=gtk_runtime_binaries,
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
        'matplotlib.backends.backend_svg',
        'bs4',
        'lxml',
        'lxml._elementpath',
        'reportlab',
        'reportlab.pdfgen',
        'reportlab.lib',
        'app.utils.skychart',
        *cairosvg_hiddenimports,
        *svglib_hiddenimports,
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
