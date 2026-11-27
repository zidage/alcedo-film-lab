"""P20 verify the Fuji layer model and render all four Fuji reversal stocks.

Input: each stock's own profiles, the hash-checked source manifest, and the ten
P18/P19 AP1 inputs from the user's RAW folder. Output: numerical evidence under
results/p20_fuji_layers/ and local 2048-pixel review images under build/tmp/.
All numerical comparison limits are defined here before the first run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fuji_layers import FujiLayers, TOPOLOGIES, STRENGTHS, ROOT, LayerParameters, rf
from development_kernel import ITERATION_TOLERANCE

sys.path.insert(0, str(ROOT / "scripts/poc/p19_astia_layers"))
from astia_layers import AstiaLayers, write_json

LOCAL = ROOT / "build/tmp/p20_fuji_layers"
RESULT = ROOT / "results/p20_fuji_layers"
SCENES = (
    "ruins",
    "aircraft",
    "boats",
    "cat",
    "mountains",
    "shop",
    "red_rock",
    "forest",
    "station",
    "night",
)
LIMITS = dict(
    neutral_removed_dye=1e-10,
    numpy_reference=2e-10,
    off_removed_dye=2e-5,
    float32_boundary=2e-5,
    astia_p19=2e-10,
    donor_direction=1e-5,
    off_photo_largest_code=1.0,
    off_photo_p999_code=0.25,
)


def verify_sources() -> list[dict]:
    """Require the declared source editions instead of substituting documents."""
    records = json.loads((Path(__file__).parent / "sources.json").read_text())
    for row in records:
        digest = hashlib.sha256((ROOT / row["path"]).read_bytes()).hexdigest()
        if digest != row["sha256"]:
            raise ValueError(f"Changed source {row['path']}: {digest}")
    return records


def checks(model: FujiLayers) -> dict:
    """Compare reciprocal development with independent interpolation and P19."""
    p = LayerParameters()
    neutral = model.neutral_exposures(p)
    ramp = neutral * (2.0 ** np.linspace(-12, 12, 1001))[:, None]
    off = model.develop_strength(ramp, 0.0)[0]
    error = max(
        float(np.abs(model.develop_strength(ramp, s)[0] - off).max())
        for s in STRENGTHS.values()
    )
    reference_off = model.base.negative_density(ramp[:, :3])[0]
    off_error = float(np.abs(reference_off - off).max())
    rng = np.random.default_rng(20)
    q = neutral * 10.0 ** rng.uniform(-8, 8, (10000, len(neutral)))
    reference = model.reference_develop(q, 0.36)
    actual, stats = model.develop_strength(q, 0.36)
    reference_error = float(np.abs(actual - reference).max())
    boundary = model.develop_strength(q, 0.36, dtype=np.float32)[0]
    boundary_error = float(np.abs(actual - boundary).max())
    # Independent donor perturbations, at fixed recipient exposure.
    directions = []
    for donor in sorted({link["donor"] for link in model.topology["links"]}):
        more = neutral.copy()
        more[donor] *= 1.1
        change = (
            model.develop_strength(more[None], 0.24)[0]
            - model.develop_strength(neutral[None], 0.24)[0]
        )[0]
        targets = sorted(
            {
                link["target"]
                for link in model.topology["links"]
                if link["donor"] == donor
            }
        )
        directions.append(
            dict(
                donor=donor,
                targets=targets,
                removed_dye_change=change.tolist(),
                within_limit=bool(np.all(change[targets] < -LIMITS["donor_direction"])),
            )
        )
    # A conservative slope bound certifies convergence of the primary-donor map.
    # Output derivative uses the recipient's removed-dye slope, donor ratio the
    # donor's maximum. This direct row bound is calculated in dye-amount units.
    rows = np.zeros(3)
    for link in model.topology["links"]:
        if link["donor"] < 3:
            target = link["target"]
            recipient_slope = np.max(
                np.diff(model.curves[target].density)
                / np.diff(model.curves[target].log_h)
            )
            rows[target] += (
                0.36
                * link["share"]
                * recipient_slope
                / model.tops[link["reservoir_curve"]]
            )
    result = dict(
        active_records=len(neutral),
        topology=model.topology,
        neutral=dict(
            largest_difference=error,
            within_limit=error <= LIMITS["neutral_removed_dye"],
        ),
        off=dict(
            largest_difference=off_error,
            within_limit=off_error <= LIMITS["off_removed_dye"],
        ),
        numpy_reference=dict(
            largest_difference=reference_error,
            within_limit=reference_error <= LIMITS["numpy_reference"],
        ),
        float32_boundary=dict(
            largest_difference=boundary_error,
            within_limit=boundary_error <= LIMITS["float32_boundary"],
            note="Float32 exposure/logarithm/output boundary; compiled core remains float64",
        ),
        donor_directions=dict(
            rows=directions, within_limit=all(r["within_limit"] for r in directions)
        ),
        iteration_bound=dict(
            largest_row_sum=float(rows.max()), within_limit=bool(rows.max() < 1.0)
        ),
        largest_iteration_count=stats["largest_iteration_count"],
    )
    if model.stock == "fuji_astia_100f":
        original = AstiaLayers()
        previous = original.develop(q, LayerParameters(0.36, 0.36, 0.36))[0]
        delta = float(np.abs(previous - actual).max())
        result["astia_p19"] = dict(
            largest_difference=delta, within_limit=delta <= LIMITS["astia_p19"]
        )
    rejected = True
    for invalid in (-1.0, np.nan, np.inf):
        bad = neutral[None].copy()
        bad[0, 0] = invalid
        try:
            model.develop_strength(bad, 0.24)
        except ValueError:
            pass
        else:
            rejected = False
    result["invalid_inputs"] = dict(within_limit=rejected)
    result["all_within_limits"] = all(
        v["within_limit"]
        for v in result.values()
        if isinstance(v, dict) and "within_limit" in v
    )
    return result


def sheet(path: Path, panels: list[tuple[str, np.ndarray]], columns: int) -> None:
    """Write a labelled photo sheet using the same local-only layout as P19."""
    # Load the named P19 helper without the same-name P20 entry point ambiguity.
    from PIL import ImageDraw, ImageFont

    w, h = 540, 410
    canvas = Image.new(
        "RGB", (columns * w, ((len(panels) + columns - 1) // columns) * h), "#181818"
    )
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 17)
    draw = ImageDraw.Draw(canvas)
    for i, (label, rgb) in enumerate(panels):
        tile = Image.fromarray((rgb * 255.0 + 0.5).astype(np.uint8))
        tile.thumbnail((530, 370), Image.Resampling.LANCZOS)
        x, y = i % columns * w, i // columns * h
        canvas.paste(
            tile, (x + (w - tile.width) // 2, y + 32 + (370 - tile.height) // 2)
        )
        draw.text((x + 5, y + 7), label, font=font, fill="white")
    canvas.save(path, quality=95, subsampling=0)


def photos(model: FujiLayers) -> dict:
    """Compare current P9 with the explicit new model and its three strengths."""
    current = rf.ReversalPreview(rf.reversal_options(model.stock))
    out = LOCAL / "review" / model.stock
    out.mkdir(parents=True, exist_ok=True)
    rows = {}
    for name in SCENES:
        root = (
            "p19_astia_layers/review"
            if name in ("station", "night")
            else "p18_astia/requested_review"
        )
        path = ROOT / f"build/tmp/{root}/{name}_ap1.npy"
        image = np.load(path)
        started = time.perf_counter()
        q, exposure = model.exposures(image, LayerParameters())
        old = current.render(image)[0]
        panels = [("Current P9", old)]
        row = dict(
            input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            shape=list(image.shape),
            exposure=exposure,
            cases={},
        )
        for label, strength in STRENGTHS.items():
            record, stats = model.develop_strength(q, strength)
            rgb = model.display(record)
            if not np.isfinite(rgb).all() or ((rgb < 0) | (rgb > 1)).any():
                raise FloatingPointError(f"{model.stock}/{name}/{label}: invalid image")
            difference = np.abs(rgb - old) * 255.0
            row["cases"][label] = dict(
                development=stats,
                mean_code_difference=float(difference.mean()),
                p999_code_difference=float(np.percentile(difference, 99.9)),
                finite=True,
            )
            if label == "off":
                baseline = model.base.render(image)[0]
                d = np.abs(rgb - baseline) * 255.0
                largest, p999 = float(d.max()), float(np.percentile(d, 99.9))
                row["off_against_uncoupled_p9"] = dict(
                    largest_code=largest,
                    p999_code=p999,
                    within_limit=largest <= LIMITS["off_photo_largest_code"]
                    and p999 <= LIMITS["off_photo_p999_code"],
                )
                if not row["off_against_uncoupled_p9"]["within_limit"]:
                    raise ArithmeticError(str(row["off_against_uncoupled_p9"]))
            else:
                panels.append((f"P20 {label}", rgb))
            Image.fromarray((rgb * 255.0 + 0.5).astype(np.uint8)).save(
                out / f"{name}_{label}.jpg", quality=96, subsampling=0
            )
        sheet(out / f"{name}_strengths.jpg", panels, 2)
        sheet(out / f"{name}_comparison.jpg", [panels[0], panels[2]], 2)
        row["elapsed_s"] = time.perf_counter() - started
        rows[name] = row
        print(
            model.stock,
            name,
            "medium diff",
            round(row["cases"]["medium"]["mean_code_difference"], 3),
            flush=True,
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checks-only", action="store_true")
    parser.add_argument("--stock", choices=tuple(TOPOLOGIES))
    args = parser.parse_args()
    LOCAL.mkdir(parents=True, exist_ok=True)
    sources = verify_sources()
    stocks = [args.stock] if args.stock else list(TOPOLOGIES)
    for stock in stocks:
        started = time.perf_counter()
        model = FujiLayers(stock)
        result = checks(model)
        result.update(
            limits=LIMITS,
            sources=sources,
            machine=dict(
                os=platform.platform(), python=platform.python_version(), gpu_used=False
            ),
            profile_sha256=hashlib.sha256(
                (ROOT / f"profiles/{stock}.json").read_bytes()
            ).hexdigest(),
        )
        write_json(RESULT / f"{stock}_checks.json", result)
        print(
            stock,
            json.dumps(
                {
                    k: v
                    for k, v in result.items()
                    if k not in ("sources", "topology", "machine")
                }
            ),
            flush=True,
        )
        if not result["all_within_limits"]:
            return 1
        if not args.checks_only:
            rows = photos(model)
            write_json(
                RESULT / f"{stock}_photos.json",
                dict(
                    stock=stock,
                    photos=rows,
                    elapsed_s=time.perf_counter() - started,
                    strengths=STRENGTHS,
                    all_finite=True,
                ),
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
