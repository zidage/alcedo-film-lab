"""Render a RAW through the P17 optical scan prototype, with current P14 as an optional comparison.

Input: a private RAW and a negative stock. Output: local image and JSON records.
The decoder is the same for every stock of a medium; no viewer default changes.
"""

from __future__ import annotations

import os

for key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMBA_NUM_THREADS",
):
    os.environ[key] = "1"

import argparse
import json
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_optical_study import Study, mp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--negative",
        default="kodak_ektar_100",
        choices=mp.CATALOG["negatives"],
    )
    parser.add_argument("--scene-light", default="as_shot")
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    settings = mp.resolve_as_shot(
        replace(
            mp.VIEWER_DEFAULTS,
            negative=args.negative,
            scene_light=args.scene_light,
        ),
        args.input,
    )
    study = Study()
    started = time.perf_counter()
    ap1, info = mp.decode_raw(
        args.input, study.pipeline.colorimetry(settings), 2048
    )
    graded = mp.fp.fk.product_grade(
        ap1,
        float(settings.exposure_ev),
        float(settings.contrast),
        float(settings.saturation),
    )
    methods = (
        ("current", "optical_spectral")
        if args.compare
        else ("optical_spectral",)
    )
    codes, stats = study.render(graded, settings, methods)
    record = {
        "method": "P17 optical spectral candidate",
        "input": str(args.input),
        "settings": asdict(settings),
        "decode": info,
        "measurements": stats,
        "elapsed_seconds": time.perf_counter() - started,
    }
    mp.write_outputs(codes["optical_spectral"], record, args.output)
    if args.compare:
        current = args.output.with_stem(args.output.stem + "_current")
        mp.write_outputs(
            codes["current"],
            {**record, "method": "P14 current Negative Scan"},
            current,
        )
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
