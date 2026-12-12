# Building a Windows executable for getsupernovae

This repository contains a Python/CustomTkinter app (`getsupernovae.py`). The supported cross-build uses the `batonogov/pyinstaller-windows` image to produce a Windows executable (`getsupernovae.exe`) with its locale, font, icon, and CustomTkinter theme assets.

Cross-build from Linux using Docker:

1. Ensure Docker is installed and running.
2. Install or extract a 64-bit Windows GTK runtime and set `GTK_RUNTIME_BIN` to its `bin` directory. It must contain `libcairo-2.dll`; the build bundles Cairo and its dependent DLLs.
3. From the project root run:

```bash
export GTK_RUNTIME_BIN=/path/to/gtk-runtime/bin
chmod +x build_windows.sh
./build_windows.sh
```

The script uses `batonogov/pyinstaller-windows:latest`. The produced Windows executable will be in `dist/getsupernovae.exe` (or `dist/getsupernovae/getsupernovae.exe`).

Notes and troubleshooting

- The PyInstaller spec includes locales, fonts, icons, sites configuration, CustomTkinter's packaged theme files, and CairoSVG and svglib support.
- If the GUI doesn't show translations, ensure compiled `.mo` files exist under `locales/<lang>/LC_MESSAGES/getsupernovae.mo`.
- If your app uses additional data files (templates, icons), add them to the `datas` list in `getsupernovae.spec`.
- On Windows, you can test the exe by running `dist\getsupernovae.exe`.

