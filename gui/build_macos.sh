#!/usr/bin/env bash
#
# Build the MarkItDown macOS app and a drag-to-install .dmg.
# Output: gui/dist/MarkItDown.app and gui/dist/MarkItDown-<version>.dmg
#
# Usage:  bash gui/build_macos.sh
#
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # gui/
REPO="$(cd "$HERE/.." && pwd)"
MARKITDOWN_EXTRAS="pptx,docx,xlsx,xls,pdf,outlook,audio-transcription,youtube-transcription"
cd "$HERE"

# Find an absolute, version-specific Python (>=3.10) that can import tkinter.
# We avoid the bare `python3` name because installing python-tk via Homebrew can
# re-point that symlink mid-build. Tk 8.6 builds (python.org) are preferred as
# they are the most reliable for PyInstaller bundling.
find_python() {
  local c
  for c in \
    "${PYTHON:-}" \
    /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/3.11/bin/python3 \
    /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 \
    /opt/homebrew/bin/python3.12 \
    /opt/homebrew/bin/python3.13 \
    /opt/homebrew/bin/python3.11 \
    "$(command -v python3.12 || true)" \
    "$(command -v python3.13 || true)" \
    "$(command -v python3 || true)"; do
    [ -n "$c" ] && [ -x "$c" ] || continue
    if "$c" -c 'import sys, tkinter; assert sys.version_info >= (3, 10)' >/dev/null 2>&1; then
      echo "$c"
      return 0
    fi
  done
  return 1
}

echo "==> 1/6  Cerco un Python con tkinter"
PYBIN="$(find_python || true)"
if [ -z "$PYBIN" ]; then
  echo "    Nessun Python con tkinter: lo installo via Homebrew (python-tk)…"
  if ! command -v brew >/dev/null 2>&1; then
    echo "    ERRORE: Homebrew non trovato. Installa Python da python.org oppure Homebrew." >&2
    exit 1
  fi
  brew install python-tk@3.12 || brew install python-tk@3.13 || true
  PYBIN="$(find_python || true)"
fi
if [ -z "$PYBIN" ]; then
  echo "    ERRORE: impossibile trovare un Python 3.10+ con tkinter." >&2
  exit 1
fi
echo "    Uso: $PYBIN ($("$PYBIN" --version 2>&1))"

echo "==> 2/6  Creo l'ambiente virtuale"
rm -rf build/venv
"$PYBIN" -m venv build/venv
# shellcheck disable=SC1091
source build/venv/bin/activate
python -m pip install --upgrade pip wheel >/dev/null

echo "==> 3/6  Installo MarkItDown (set offline) e gli strumenti di build"
python -m pip install "${REPO}/packages/markitdown[${MARKITDOWN_EXTRAS}]"
python -m pip install -r requirements.txt

echo "==> 4/6  Genero le icone"
python packaging/make_icons.py

echo "==> 5/6  Compilo l'app con PyInstaller"
rm -rf build/pyi dist/MarkItDown dist/MarkItDown.app
pyinstaller --noconfirm --clean \
  --workpath build/pyi \
  --distpath dist \
  packaging/markitdown_gui.spec

echo "==> 6/6  Creo il .dmg"
VERSION="$(python -c 'import markitdown; print(markitdown.__version__)')"
DMG="dist/MarkItDown-${VERSION}.dmg"
rm -f "$DMG"
STAGING="$(mktemp -d)"
cp -R "dist/MarkItDown.app" "$STAGING/"
ln -s /Applications "$STAGING/Applications"
hdiutil create -volname "MarkItDown" -srcfolder "$STAGING" -ov -format UDZO "$DMG" >/dev/null
rm -rf "$STAGING"

echo ""
echo "✅ Fatto!"
echo "   App: $HERE/dist/MarkItDown.app"
echo "   DMG: $HERE/$DMG   <-- invia questo file ai tuoi amici Mac"
