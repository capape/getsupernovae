#!/usr/bin/env bash
# Cross-build a Windows exe from Linux using PyInstaller in a Wine-based Docker container.
# Requires Docker installed and enough disk space.
# Usage: ./build_windows.sh
set -euo pipefail

if [[ -z "${GTK_RUNTIME_BIN:-}" || ! -f "$GTK_RUNTIME_BIN/libcairo-2.dll" ]]; then
    echo "Set GTK_RUNTIME_BIN to a Windows GTK runtime bin directory containing libcairo-2.dll." >&2
    exit 1
fi
GTK_RUNTIME_BIN="$(realpath "$GTK_RUNTIME_BIN")"

echo "Building Windows executable using Docker..."
echo "This may take several minutes on first run..."
echo ""

# Use the batonogov image 
IMAGE="batonogov/pyinstaller-windows:latest"

# Create dist directory if it doesn't exist
mkdir -p dist

echo "Running PyInstaller in Docker..."
# Run PyInstaller using the image's entrypoint
docker run \
  -v "$(pwd):/src" \
  -v "$GTK_RUNTIME_BIN:/gtk-runtime:ro" \
  -e GTK_RUNTIME_BIN=/gtk-runtime \
  $IMAGE

if [ -d "dist/getsupernovae" ]; then
    echo ""
    echo "✓ Build successful!"
    ls -lh dist/getsupernovae/
    echo ""
    echo "The Windows executable is ready: dist/getsupernovae/getsupernovae.exe"
elif [ -f "dist/getsupernovae.exe" ]; then
    echo ""
    echo "✓ Build successful!"
    ls -lh dist/getsupernovae.exe
    echo ""
    echo "The Windows executable is ready: dist/getsupernovae.exe"
else
    echo ""
    echo "✗ Build failed - executable not found in dist/"
    echo "Check the output above for errors"
    exit 1
fi