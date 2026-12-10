"""Paper grain tile for the landing page's Research Lab sheets.

Writes web/public/home/sheet-grain.png: a 128 x 128 RGBA tile of fine,
seamless noise in a warm near-black, at the same strength as the SVG
feTurbulence grain it replaces (alpha about 0.016 to 0.064, mean 0.04).

Why a raster tile: the SVG filter was measured to add about 0.3 s of GPU
raster work, with a 0.1 s frame, the first time the sheets scroll into view
(their 3D transforms make Chrome re-run the filter per tile). A decoded PNG
tiles at no cost. Owner's scroll corrections, 10 December 2026.

Run from web/:  ../.venv/Scripts/python.exe scripts/sheet_grain.py
"""

from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 128
SEED = 1210
# Warm near-black, as the SVG's feColorMatrix (0.10, 0.08, 0.08).
RGB = (26, 20, 20)
# Alpha range of the SVG grain: 0.16 (rect opacity) * 0.5 (matrix) * noise in [0.2, 0.8].
ALPHA_LO, ALPHA_HI = 0.016, 0.064


def tile() -> np.ndarray:
    rng = np.random.default_rng(SEED)
    noise = rng.random((SIZE, SIZE))
    # A light 3 x 3 wrap-around blur: the SVG's base frequency 0.9 is just under one cycle per pixel.
    acc = np.zeros_like(noise)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            acc += np.roll(np.roll(noise, dy, axis=0), dx, axis=1) * (2.0 if dx == dy == 0 else 1.0)
    acc /= 10.0
    acc = (acc - acc.min()) / (acc.max() - acc.min())
    alpha = ALPHA_LO + (ALPHA_HI - ALPHA_LO) * acc
    rgba = np.empty((SIZE, SIZE, 4), dtype=np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = RGB
    rgba[..., 3] = np.round(alpha * 255).astype(np.uint8)
    return rgba


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "public" / "home" / "sheet-grain.png"
    Image.fromarray(tile(), "RGBA").save(out, optimize=True)
    print(f"{out} {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
