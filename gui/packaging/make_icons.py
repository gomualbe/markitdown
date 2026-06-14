#!/usr/bin/env python3
"""Generate the application icons (PNG, ICO and, on macOS, ICNS).

A small self-contained logo is drawn with Pillow so the build does not depend on
any binary asset checked into the repo. Run from anywhere:

    python gui/packaging/make_icons.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"
BASE_SIZE = 1024
BG_TOP = (37, 99, 235)      # blue
BG_BOTTOM = (29, 78, 216)   # darker blue
FG = (255, 255, 255)


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _draw_base() -> Image.Image:
    img = Image.new("RGBA", (BASE_SIZE, BASE_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded square with a vertical gradient.
    radius = int(BASE_SIZE * 0.22)
    gradient = Image.new("RGB", (1, BASE_SIZE))
    for y in range(BASE_SIZE):
        t = y / BASE_SIZE
        gradient.putpixel(
            (0, y),
            tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3)),
        )
    gradient = gradient.resize((BASE_SIZE, BASE_SIZE))
    mask = Image.new("L", (BASE_SIZE, BASE_SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, BASE_SIZE - 1, BASE_SIZE - 1], radius=radius, fill=255
    )
    img.paste(gradient, (0, 0), mask)

    # "M" with a down-arrow underline — the MarkItDown mark.
    font = _load_font(int(BASE_SIZE * 0.5))
    draw.text(
        (BASE_SIZE / 2, BASE_SIZE * 0.42),
        "M",
        font=font,
        fill=FG,
        anchor="mm",
    )
    # Down arrow (to Markdown).
    cx, ay = BASE_SIZE / 2, BASE_SIZE * 0.74
    w = BASE_SIZE * 0.16
    draw.line([(cx, ay - w * 0.7), (cx, ay + w * 0.5)], fill=FG, width=int(BASE_SIZE * 0.045))
    draw.polygon(
        [(cx - w * 0.6, ay + w * 0.1), (cx + w * 0.6, ay + w * 0.1), (cx, ay + w * 0.8)],
        fill=FG,
    )
    return img


def _write_png(img: Image.Image) -> None:
    img.save(ASSETS / "icon.png")
    img.resize((512, 512)).save(ASSETS / "icon_512.png")


def _write_ico(img: Image.Image) -> None:
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(ASSETS / "icon.ico", sizes=sizes)


def _write_icns(img: Image.Image) -> None:
    """macOS only: build an .icns via the system `iconutil` tool."""
    if sys.platform != "darwin" or shutil.which("iconutil") is None:
        return
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "icon.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            img.resize((size, size)).save(iconset / f"icon_{size}x{size}.png")
            img.resize((size * 2, size * 2)).save(iconset / f"icon_{size}x{size}@2x.png")
        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset), "-o", str(ASSETS / "icon.icns")],
            check=True,
        )


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    img = _draw_base()
    _write_png(img)
    _write_ico(img)
    _write_icns(img)
    made = [p.name for p in ASSETS.iterdir() if p.suffix in (".png", ".ico", ".icns")]
    print("Icone generate in", ASSETS, "->", ", ".join(sorted(made)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
