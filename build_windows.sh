#!/usr/bin/env bash
# Cross-build a Windows exe from Linux using PyInstaller in a Wine-based Docker container.
# Requires Docker installed and enough disk space.
# Usage: ./build_windows.sh (optionally set DIST_DIR to choose the output directory)
set -euo pipefail

GTK_RUNTIME_URL="https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases/download/2022-01-04/gtk3-runtime-3.24.31-2022-01-04-ts-win64.exe"
GTK_RUNTIME_SHA256="d05e1488ca0e6ffaabb579bbeb82113c099152ca4260ebc63084b0dd174d4558"

if [[ -z "${GTK_RUNTIME_BIN:-}" ]]; then
    GTK_RUNTIME_CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/getsupernovae/gtk-runtime-3.24.31"
    GTK_RUNTIME_INSTALLER="$GTK_RUNTIME_CACHE_DIR/gtk-runtime.exe"
    GTK_RUNTIME_ROOT="$GTK_RUNTIME_CACHE_DIR/extracted"

    if [[ ! -f "$GTK_RUNTIME_INSTALLER" ]]; then
        if ! command -v curl >/dev/null 2>&1; then
            echo "curl is required to download the GTK runtime." >&2
            exit 1
        fi
        if ! command -v sha256sum >/dev/null 2>&1; then
            echo "sha256sum is required to verify the GTK runtime download." >&2
            exit 1
        fi
        mkdir -p "$GTK_RUNTIME_CACHE_DIR"
        curl --fail --location --retry 3 "$GTK_RUNTIME_URL" \
            -o "$GTK_RUNTIME_INSTALLER.part"
        if ! printf '%s  %s\n' "$GTK_RUNTIME_SHA256" "$GTK_RUNTIME_INSTALLER.part" \
            | sha256sum --check --status; then
            echo "Downloaded GTK runtime failed SHA-256 verification." >&2
            exit 1
        fi
        mv "$GTK_RUNTIME_INSTALLER.part" "$GTK_RUNTIME_INSTALLER"
    fi

    if ! command -v sha256sum >/dev/null 2>&1; then
        echo "sha256sum is required to verify the GTK runtime." >&2
        exit 1
    fi
    if ! printf '%s  %s\n' "$GTK_RUNTIME_SHA256" "$GTK_RUNTIME_INSTALLER" \
        | sha256sum --check --status; then
        echo "Cached GTK runtime failed SHA-256 verification." >&2
        exit 1
    fi

    mkdir -p "$GTK_RUNTIME_ROOT"
    cairo_dll="$(find "$GTK_RUNTIME_ROOT" -type f -name libcairo-2.dll -print -quit)"
    if [[ -z "$cairo_dll" ]]; then
        if ! command -v 7z >/dev/null 2>&1; then
            echo "7z is required to extract the GTK runtime installer." >&2
            exit 1
        fi
        7z x "$GTK_RUNTIME_INSTALLER" "-o$GTK_RUNTIME_ROOT" -y >/dev/null
        cairo_dll="$(find "$GTK_RUNTIME_ROOT" -type f -name libcairo-2.dll -print -quit)"
    fi
    if [[ -z "$cairo_dll" ]]; then
        echo "The GTK runtime archive did not contain libcairo-2.dll." >&2
        exit 1
    fi
    GTK_RUNTIME_BIN="$(dirname "$cairo_dll")"
elif [[ ! -f "$GTK_RUNTIME_BIN/libcairo-2.dll" ]]; then
    echo "GTK_RUNTIME_BIN must point to a Windows GTK runtime bin directory containing libcairo-2.dll." >&2
    exit 1
fi
GTK_RUNTIME_BIN="$(realpath "$GTK_RUNTIME_BIN")"

echo "Building Windows executable using Docker..."
echo "This may take several minutes on first run..."
echo ""

# Use the batonogov image 
IMAGE="batonogov/pyinstaller-windows:latest"

# Create dist directory if it doesn't exist
DIST_DIR="${DIST_DIR:-dist}"
mkdir -p "$DIST_DIR"
DIST_DIR="$(realpath "$DIST_DIR")"

echo "Running PyInstaller in Docker..."
# Run PyInstaller using the image's entrypoint
docker run \
  -v "$(pwd):/src" \
  -v "$DIST_DIR:/src/dist" \
  -v "$GTK_RUNTIME_BIN:/gtk-runtime:ro" \
  -e GTK_RUNTIME_BIN=Z:/gtk-runtime \
  $IMAGE

if [ -d "$DIST_DIR/getsupernovae" ]; then
    echo ""
    echo "✓ Build successful!"
    ls -lh "$DIST_DIR/getsupernovae/"
    echo ""
    echo "The Windows executable is ready: $DIST_DIR/getsupernovae/getsupernovae.exe"
elif [ -f "$DIST_DIR/getsupernovae.exe" ]; then
    echo ""
    echo "✓ Build successful!"
    ls -lh "$DIST_DIR/getsupernovae.exe"
    echo ""
    echo "The Windows executable is ready: $DIST_DIR/getsupernovae.exe"
else
    echo ""
    echo "✗ Build failed - executable not found in $DIST_DIR/"
    echo "Check the output above for errors"
    exit 1
fi
