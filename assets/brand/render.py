"""Rebuild the Owl’ffer exports in this folder and the copies the docs site serves.

Needs rsvg-convert (librsvg) and Pillow. Run from the repository root:

    python assets/brand/render.py
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image

BRAND = Path(__file__).resolve().parent
DOCS = BRAND.parents[1] / "docs"


def svg(source: str, size: int, target: str, height: int | None = None) -> None:
    args = ["rsvg-convert", "-w", str(size), "-h", str(height or size), source, "-o", target]
    subprocess.run(args, cwd=BRAND, check=True)


def main() -> None:
    # Small sizes use the tab treatment from OfferPlus: larger features in a rounded tile.
    for size in (16, 32, 48):
        svg("owlffer.svg", size, f"favicon-{size}.png")
    small = [Image.open(BRAND / f"favicon-{size}.png") for size in (16, 32)]
    Image.open(BRAND / "favicon-48.png").save(BRAND / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)], append_images=small)
    # iOS rounds its own corners, so the Apple touch icon uses the full-bleed variant.
    svg("owlffer-maskable.svg", 180, "apple-touch-icon.png")
    # Larger sizes show the unchanged calm portrait.
    portrait = Image.open(BRAND / "owlffer-portrait.png")
    portrait.resize((512, 512), Image.LANCZOS).save(BRAND / "owlffer-512.png", optimize=True)
    svg("social-preview.svg", 1280, "social-preview.png", height=640)

    for name in (
        "owlffer.svg",
        "favicon.ico",
        "favicon-16.png",
        "favicon-32.png",
        "apple-touch-icon.png",
        "social-preview.png",
    ):
        shutil.copyfile(BRAND / name, DOCS / name)


if __name__ == "__main__":
    main()
