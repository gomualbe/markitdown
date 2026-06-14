# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the MarkItDown GUI (macOS .app and Windows onedir).

Run from the ``gui/`` directory:

    pyinstaller --noconfirm --clean --workpath build/pyi --distpath dist \
        packaging/markitdown_gui.spec
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

SPEC_DIR = Path(SPECPATH)            # gui/packaging
GUI_DIR = SPEC_DIR.parent            # gui
ASSETS = GUI_DIR / "assets"

datas = []
binaries = []
hiddenimports = []

# Packages that ship data files and/or native libraries which PyInstaller's
# static analysis does not pick up on its own. magika in particular ships the
# ONNX model it loads at runtime — without this the app crashes on first use.
for pkg in (
    "markitdown",
    "magika",
    "onnxruntime",
    "pdfminer",
    "pdfplumber",
    "pptx",
    "mammoth",
):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception as exc:  # pragma: no cover
        print(f"[spec] collect_all skipped for {pkg!r}: {exc}")

# Optional converters are imported lazily inside markitdown (inside functions or
# try/except blocks), so they must be named explicitly to be bundled.
hiddenimports += [
    "pandas",
    "openpyxl",
    "xlrd",
    "lxml",
    "lxml.etree",
    "lxml._elementpath",
    "olefile",
    "pydub",
    "speech_recognition",
    "youtube_transcript_api",
    "bs4",
    "markdownify",
    "defusedxml",
    "defusedxml.ElementTree",
    "charset_normalizer",
    "PIL",
    "PIL.Image",
]
hiddenimports += collect_submodules("markitdown")

icon_icns = ASSETS / "icon.icns"
icon_ico = ASSETS / "icon.ico"
mac_icon = str(icon_icns) if icon_icns.exists() else None
win_icon = str(icon_ico) if icon_ico.exists() else None

a = Analysis(
    [str(GUI_DIR / "run.py")],
    pathex=[str(GUI_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter.test", "test", "tests"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MarkItDown",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=(win_icon if sys.platform.startswith("win") else mac_icon),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MarkItDown",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="MarkItDown.app",
        icon=mac_icon,
        bundle_identifier="com.markitdown.gui",
        info_plist={
            "CFBundleName": "MarkItDown",
            "CFBundleDisplayName": "MarkItDown",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
            "LSApplicationCategoryType": "public.app-category.productivity",
        },
    )
