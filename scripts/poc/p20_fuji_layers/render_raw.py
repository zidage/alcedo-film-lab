"""Render one RAW through a selected P20 Fuji reversal material.

Input: a RAW file, Fuji stock and explicit strength. Output: a local JPEG or
TIFF plus the parameters and stage measurements. No viewer default is changed.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fuji_layers import FujiLayers, TOPOLOGIES, STRENGTHS, ROOT

sys.path.insert(0, str(ROOT / "scripts/poc/p6_mvp_gui"))
import mvp_pipeline as mp


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stock", required=True, choices=tuple(TOPOLOGIES))
    parser.add_argument("--strength", choices=tuple(STRENGTHS), default="medium")
    parser.add_argument("--long-edge", type=int, default=2048)
    args = parser.parse_args()
    model = FujiLayers(args.stock)
    ap1, decode = mp.decode_raw(args.input, model.base.c, args.long_edge)
    image, stages = model.render(ap1, STRENGTHS[args.strength])
    record = dict(
        input=str(args.input),
        stock=args.stock,
        strength=args.strength,
        coefficient=STRENGTHS[args.strength],
        decode=decode,
        stages=stages,
        extra_grade="none, matching P18/P19 review",
        topology=model.topology,
        input_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),
    )
    for path in mp.write_outputs(image, record, args.output):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
