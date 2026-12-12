# Building a Windows executable for getsupernovae

This repository contains a Python/CustomTkinter app (`getsupernovae.py`). The supported cross-build uses the `batonogov/pyinstaller-windows` image to produce a Windows executable (`getsupernovae.exe`) with its locale, font, icon, and CustomTkinter theme assets.

Cross-build from Linux using Docker:

1. Ensure Docker is installed and running.
2. Ensure `curl`, `sha256sum`, and `7z` are installed. On the first build, the script downloads and verifies the pinned 64-bit GTK runtime in the user cache, then extracts it.
3. From the project root run:

```bash
chmod +x build_windows.sh
./build_windows.sh
```

To use an existing 64-bit GTK runtime instead, set `GTK_RUNTIME_BIN` to its `bin` directory containing `libcairo-2.dll`.

The script uses `batonogov/pyinstaller-windows:latest`. The produced Windows executable will be in `dist/getsupernovae.exe` (or `dist/getsupernovae/getsupernovae.exe`).
Set `DIST_DIR` to write the build output elsewhere, for example `DIST_DIR=/tmp/getsup-windows ./build_windows.sh`.

Notes and troubleshooting

- The PyInstaller spec includes locales, fonts, icons, sites configuration, CustomTkinter's packaged theme files, and CairoSVG and svglib support.
- If the GUI doesn't show translations, ensure compiled `.mo` files exist under `locales/<lang>/LC_MESSAGES/getsupernovae.mo`.
- If your app uses additional data files (templates, icons), add them to the `datas` list in `getsupernovae.spec`.
- On Windows, you can test the exe by running `dist\getsupernovae.exe`.

