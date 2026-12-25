#!/usr/bin/env python3
"""Draw the catalog icon as a 64 px PNG: a grid of chips, each a short vector.

A 4 x 4 grid of square chips in the density ramp of the styles, each with a
row of bars standing for its embedding. No third-party logo is used. stac-js
rejects SVG icons, hence PNG.

    python3 tools/icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "catalog" / "_assets" / "icon.png"
S = 256  # drawn at 4x, saved at 64 px
RAMP = ["#a1dab4", "#41b6c4", "#2c7fb8", "#253494"]


def main() -> None:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=48, fill="#16313f")
    step, pad, gap = 50, 28, 6
    for r in range(4):
        for c in range(4):
            x, y = pad + c * step, pad + r * step
            d.rectangle([x, y, x + step - gap, y + step - gap], fill=RAMP[(r + c) % 4])
            for k in range(4):
                h = 8 + ((r * 7 + c * 5 + k * 3) % 4) * 6
                bx = x + 6 + k * 9
                d.rectangle([bx, y + step - gap - 6 - h, bx + 5, y + step - gap - 6],
                            fill="#ffffcc")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.resize((64, 64), Image.LANCZOS).save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
