"""Render P18 comparisons from the user's selected CC SA 4.0 RAW directory.

Input: eight named RAW files and the previous Astia profile. Output: full-size
JPEGs, comparison sheets and decoded AP1 arrays under build/tmp/p18_astia/;
numeric differences and input hashes under results/p18_astia_digitization/.
Use the existing P6 RAW decoder at 2048 pixels and the unchanged P9 light table.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from digitize_astia import LOCAL, ROOT, STEM, write_json

sys.path.insert(0, str(ROOT / "scripts/poc/p6_mvp_gui"))
sys.path.insert(0, str(ROOT / "scripts/poc/p9_reversal_light_table"))
import mvp_pipeline as mp  # noqa: E402
import reversal_film as rf  # noqa: E402

RAW_DIR = Path("D:/Projects/pu-erh_lab/alcedo_studio/tests/resources/sample_images/raw/cc sa 4.0")
FILES = {
    "ruins": ("2026-06-02_16-20-20_-_Z6P_3536.NEF", "Daylight ruins, foliage, flowers, blue sky"),
    "aircraft": ("bazdesh - pixls.us.RAF", "Red, yellow and blue aircraft, grass and sky"),
    "boats": ("IMG_9830.CR2", "Red and blue boats, white hulls, cyan water"),
    "cat": ("mino - pixls.us - 1.ARW", "Cat fur and sunlit green foliage"),
    "mountains": ("mino - pixls.us - 3.ARW", "Mountains, snow, lake and blue sky"),
    "shop": ("streetfighter - pixls.us.ARW", "Many colours, flowers and window reflections"),
    "red_rock": ("LaurentFromSF - pixls.us.CR2", "Orange-red rock, pale blue sky and deep shadows"),
    "forest": ("bestman8 - pixls.us.ARW", "Forest, backlight and deep shadows"),
}


def image_from_rgb(rgb: np.ndarray) -> Image.Image:
    """Encode a verified display image as an 8-bit RGB image."""
    if not np.isfinite(rgb).all() or ((rgb < 0) | (rgb > 1)).any():
        raise FloatingPointError("Astia image must be finite and within 0 to 1")
    return Image.fromarray((rgb * 255. + .5).astype(np.uint8))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--previous-profile", type=Path, required=True)
    args = parser.parse_args()
    previous = json.loads(args.previous_profile.read_text(encoding="utf-8"))
    rf.p0.PROFILE_OVERRIDES[STEM] = previous
    try:
        old = rf.ReversalPreview(rf.reversal_options(STEM, physics={}))
    finally:
        rf.p0.PROFILE_OVERRIDES.pop(STEM)
    current = rf.ReversalPreview(rf.reversal_options(STEM))
    out = LOCAL / "requested_review"
    out.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 19)
    results = dict(raw_directory=str(args.raw_dir), long_edge=2048,
                   scene_light="reference (D55, white-balanced RAW input)",
                   grade="No additional exposure, contrast or saturation adjustment",
                   method="light_table", gpu_used=False, photos={})
    overview = Image.new("RGB", (1648, 4 * 590), "#181818")
    for index, (name, (filename, subject)) in enumerate(FILES.items()):
        path = args.raw_dir / filename
        ap1, decode = mp.decode_raw(path, current.c, long_edge=2048)
        np.save(out / f"{name}_ap1.npy", ap1)
        before, _ = old.render(ap1)
        after, _ = current.render(ap1)
        difference = np.abs(after - before) * 255.
        result = dict(file=filename, subject=subject, raw_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                      decode=decode, ap1_shape=list(ap1.shape), finite=True,
                      mean_absolute_code_difference=float(difference.mean()),
                      p999_code_difference=float(np.percentile(difference, 99.9)),
                      largest_code_difference=float(difference.max()))
        pair = Image.new("RGB", (1648, 620), "#181818")
        draw = ImageDraw.Draw(pair)
        for k, (label, rgb) in enumerate((("Previous Fotufilm data", before), ("P18 manufacturer data", after))):
            image = image_from_rgb(rgb)
            image.save(out / f"{name}_{'previous' if k == 0 else 'p18'}.jpg", quality=96, subsampling=0)
            tile = image.copy()
            tile.thumbnail((816, 575), Image.Resampling.LANCZOS)
            pair.paste(tile, (k * 824 + (824 - tile.width) // 2, 40 + (575 - tile.height) // 2))
            draw.text((k * 824 + 8, 9), f"{name} | {label}", font=font, fill="white")
        pair.save(out / f"{name}_comparison.jpg", quality=95, subsampling=0)
        tile = image_from_rgb(after)
        tile.thumbnail((810, 550), Image.Resampling.LANCZOS)
        x, y = index % 2 * 824, index // 2 * 590
        overview.paste(tile, (x + (824 - tile.width) // 2, y + 30))
        ImageDraw.Draw(overview).text((x + 8, y + 5), f"{name} | P18 Astia 100F", font=font, fill="white")
        results["photos"][name] = result
        print(name, json.dumps(result), flush=True)
    overview.save(out / "all_p18.jpg", quality=95, subsampling=0)
    write_json(ROOT / "results/p18_astia_digitization/requested_photos.json", results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
