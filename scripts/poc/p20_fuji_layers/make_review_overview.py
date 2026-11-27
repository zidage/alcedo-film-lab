"""Arrange P20 local comparisons for the three newly added Fuji materials.

Input: completed comparison sheets under build/tmp/p20_fuji_layers/review/.
Output: two labelled overviews, local only. No source photo is published.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
REVIEW = ROOT / "build/tmp/p20_fuji_layers/review"
STOCKS = {
    "fuji_velvia_50": "Velvia 50",
    "fuji_velvia_100": "Velvia 100",
    "fuji_provia_100f": "Provia 100F",
}


def main() -> int:
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 23)
    for scene in ("boats", "ruins"):
        images = [
            Image.open(REVIEW / stock / f"{scene}_comparison.jpg").convert("RGB")
            for stock in STOCKS
        ]
        row_height = images[0].height + 36
        canvas = Image.new("RGB", (images[0].width, row_height * 3), "#181818")
        draw = ImageDraw.Draw(canvas)
        for index, (name, image) in enumerate(zip(STOCKS.values(), images)):
            y = index * row_height
            draw.text((7, y + 5), name, font=font, fill="white")
            canvas.paste(image, (0, y + 36))
        path = REVIEW / f"{scene}_other_fuji.jpg"
        canvas.save(path, quality=95, subsampling=0)
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
