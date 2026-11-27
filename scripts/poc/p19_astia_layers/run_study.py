"""Run P19 numerical checks and labelled Astia auxiliary-layer photo comparisons.

Input: hash-checked sources, P18 profile, eight P18 AP1 images and two RAW files
from the directory selected by the user. Output: results/p19_astia_layers/*.json
and local images under build/tmp/p19_astia_layers/. No viewer default is changed.
All numerical limits below are defined before the comparisons run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from astia_layers import AstiaLayers, CANDIDATES, ROOT, write_json

sys.path.insert(0, str(ROOT / "scripts/poc/p18_astia_digitization"))
from render_astia_review import FILES, RAW_DIR
import mvp_pipeline as mp

LOCAL = ROOT / "build/tmp/p19_astia_layers"
RESULT = ROOT / "results/p19_astia_layers"
LIMITS = dict(neutral_removed_dye=1e-10, baseline_removed_dye=2e-5,
              float32_boundary_removed_dye=2e-5, auxiliary_integral_relative=1e-10,
              baseline_photo_largest_code=1., baseline_photo_p999_code=.25,
              directional_difference=1e-5)


def verify_sources() -> list[dict]:
    """Reject a changed source or profile before running a measurement."""
    records = json.loads((Path(__file__).parent / "sources.json").read_text())
    for row in records:
        digest = hashlib.sha256((ROOT / row["path"]).read_bytes()).hexdigest()
        if digest != row["sha256"]:
            raise ValueError(f"Changed source: {row['path']}, SHA-256 {digest}")
    return records


def run_checks(model: AstiaLayers) -> dict:
    """Check neutral preservation, baseline equivalence, direction and numerics."""
    p = CANDIDATES["both_medium"]
    neutral = model.neutral_exposures(p)
    multiplier = 2. ** np.linspace(-12, 12, 1001)
    q = multiplier[:, None] * neutral
    baseline, _ = model.develop(q, CANDIDATES["baseline"])
    neutral_error = max(float(np.abs(model.develop(q, candidate)[0] - baseline).max())
                        for candidate in CANDIDATES.values())
    direct, _ = model.base.negative_density(q[:, :3])
    baseline_error = float(np.abs(baseline - direct).max())
    rng = np.random.default_rng(19)
    random_q = neutral * 10. ** rng.uniform(-8, 8, (10000, 5))
    high_precision, _ = model.develop(random_q, CANDIDATES["both_high"])
    boundary32, _ = model.develop(random_q, CANDIDATES["both_high"], dtype=np.float32)
    precision_error = float(np.abs(high_precision - boundary32).max())
    # Warm-colour exposures: green donor below the red recipient's neutral
    # contribution, red donor above green/blue recipients. No skin detector.
    warm = neutral * np.array([2., 1., .5, 1., 2.])
    warm_base, _ = model.develop(warm[None], CANDIDATES["baseline"])
    warm_new, _ = model.develop(warm[None], p)
    # Remaining dye changes are the negative of removed dye changes.
    dye_change = (warm_base - warm_new)[0]
    direction_ok = bool(dye_change[0] < -LIMITS["directional_difference"]
                        and np.all(dye_change[1:] > LIMITS["directional_difference"]))
    donor_changes = []
    for donor in (3, 4):
        more = neutral.copy()
        more[donor] *= 1.1
        donor_changes.append((model.develop(more[None], p)[0]
                              - model.develop(neutral[None], p)[0])[0])
    antagonism_ok = bool(donor_changes[0][0] < -LIMITS["directional_difference"]
                         and np.all(donor_changes[1][1:] < -LIMITS["directional_difference"]))
    # Compare projected weights with an independent fine-grid trapezoid integral.
    weights = model.auxiliary_weights(p)
    grid = model.base.film.grid
    wl, fine = grid.wavelengths, grid.fine_wavelengths
    variables = rng.uniform(.01, 1., (32, len(wl))) * model.base.light("D55")
    bands = np.stack([np.exp(-.5 * ((fine-p.green_peak_nm)/p.green_sigma_nm)**2),
                      np.exp(-.5 * ((fine-p.red_peak_nm)/p.red_sigma_nm)**2)])
    fine_grey = np.interp(fine, wl, .18 * model.base.light("D55"))
    normalization = np.trapezoid(bands * fine_grey, fine, axis=1)
    direct_integrals = np.stack([np.trapezoid(bands * np.interp(fine, wl, v), fine, axis=1)
                                 / normalization for v in variables])
    projected = variables @ weights.T
    integral_error = float(np.max(np.abs(projected-direct_integrals) / np.maximum(direct_integrals, 1e-300)))
    zero_record, zero_stats = model.develop(np.zeros((1, 5)), p)
    zero_ok = bool(np.isfinite(zero_record).all() and zero_stats["zero_exposures"] == 5)
    invalid_rejected = True
    for invalid in (-1., np.nan, np.inf):
        bad = np.ones((1, 5))
        bad[0, 0] = invalid
        try:
            model.develop(bad, p)
        except ValueError:
            pass
        else:
            invalid_rejected = False
    checks = dict(
        neutral_curve=dict(largest_difference=neutral_error, limit=LIMITS["neutral_removed_dye"],
                           within_limit=neutral_error <= LIMITS["neutral_removed_dye"]),
        zero_strength=dict(largest_difference=baseline_error, limit=LIMITS["baseline_removed_dye"],
                           within_limit=baseline_error <= LIMITS["baseline_removed_dye"]),
        float32_boundary=dict(largest_difference=precision_error, limit=LIMITS["float32_boundary_removed_dye"],
                              note="Float32 inputs/logarithms/output; NumPy interpolation evaluates in float64. This is not GPU verification.",
                              within_limit=precision_error <= LIMITS["float32_boundary_removed_dye"]),
        donor_direction=dict(remaining_dye_change_cmy=dye_change.tolist(), within_limit=direction_ok),
        donor_antagonism=dict(removed_dye_change_green_donor=donor_changes[0].tolist(),
                              removed_dye_change_red_donor=donor_changes[1].tolist(),
                              within_limit=antagonism_ok),
        auxiliary_integral=dict(largest_relative_difference=integral_error,
                                limit=LIMITS["auxiliary_integral_relative"],
                                within_limit=integral_error <= LIMITS["auxiliary_integral_relative"]),
        zero_light=dict(within_limit=zero_ok), invalid_inputs=dict(within_limit=invalid_rejected),
    )
    checks["all_within_limits"] = all(c["within_limit"] for c in checks.values())
    return checks


def spectral_check(model: AstiaLayers) -> dict:
    """Record spectral discrimination at fixed scene Y, without a colour target."""
    p = CANDIDATES["both_medium"]
    wl = model.base.film.grid.wavelengths
    weights = model.auxiliary_weights(p)
    bands = np.stack([np.exp(-.5 * ((wl-x)/8.)**2) for x in (500., 520., 540., 620., 650., 680.)])
    illuminant = model.base.light("D55")
    spectra = bands * illuminant
    y = model.base.c.xyz(spectra)[:, 1]
    spectra *= (.18/y)[:, None]
    main = model.base.c.layer_exposure(spectra) * model.base.layer_gain
    q = np.concatenate([main, spectra @ weights.T], axis=1)
    original, _ = model.develop(q, CANDIDATES["baseline"])
    changed, _ = model.develop(q, p)
    return dict(centres_nm=[500, 520, 540, 620, 650, 680], sigma_nm=8.,
                quantity="Synthetic narrow bands, all Y=0.18; no real-scene claim",
                remaining_dye_change=(original-changed).tolist())


def write_pair(path: Path, panels: list[tuple[str, np.ndarray]], columns: int) -> None:
    """Write a labelled local review sheet without publishing the photographs."""
    width, height = 600, 440
    rows = (len(panels)+columns-1)//columns
    sheet = Image.new("RGB", (columns*width, rows*height), "#181818")
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18)
    draw = ImageDraw.Draw(sheet)
    for index, (label, rgb) in enumerate(panels):
        if not np.isfinite(rgb).all() or ((rgb < 0) | (rgb > 1)).any():
            raise FloatingPointError(f"Invalid display output: {label}")
        image = Image.fromarray((rgb*255.+.5).astype(np.uint8))
        image.thumbnail((590, 400), Image.Resampling.LANCZOS)
        x, y = index%columns*width, index//columns*height
        sheet.paste(image, (x+(width-image.width)//2, y+34+(400-image.height)//2))
        draw.text((x+7, y+8), label, fill="white", font=font)
    sheet.save(path, quality=95, subsampling=0)


def run_photos(model: AstiaLayers) -> dict:
    """Use the exact requested RAW folder; keep all image work sequential."""
    cases = dict(FILES)
    cases.update(station=("aka - pixls.us.CR3", "Station and people, small skin regions"),
                 night=("IMG_2026-08-24_20-59_0195.CR3", "Night light painting"))
    out = LOCAL / "review"
    out.mkdir(parents=True, exist_ok=True)
    rows = {}
    for name, (filename, subject) in cases.items():
        cache = ROOT / f"build/tmp/p18_astia/requested_review/{name}_ap1.npy"
        path = RAW_DIR / filename
        if name in FILES:
            image = np.load(cache)
            decode = dict(processed_long_edge=int(max(image.shape[:2])), source="P18 AP1 cache from the same RAW")
        else:
            image, decode = mp.decode_raw(path, model.base.c, long_edge=2048)
            np.save(out / f"{name}_ap1.npy", image)
        started = time.perf_counter()
        q, exposure_stats = model.exposures(image, CANDIDATES["both_medium"])
        rows[name] = dict(file=filename, subject=subject, decode=decode,
                          raw_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                          exposure=exposure_stats, cases={})
        panels = []
        baseline = None
        for label, parameters in CANDIDATES.items():
            record, development_stats = model.develop(q, parameters)
            rgb = model.display(record)
            if not np.isfinite(rgb).all() or ((rgb < 0) | (rgb > 1)).any():
                raise FloatingPointError(f"P19 {name}/{label}: invalid display image")
            Image.fromarray((rgb*255.+.5).astype(np.uint8)).save(
                out / f"{name}_{label}.jpg", quality=96, subsampling=0)
            if baseline is None:
                baseline = rgb
                existing = model.base.render(image)[0]
                difference = np.abs(existing-rgb)*255.
                largest, p999 = float(difference.max()), float(np.percentile(difference, 99.9))
                rows[name]["baseline_against_p9"] = dict(
                    largest_code=largest, p999_code=p999,
                    within_limit=largest <= LIMITS["baseline_photo_largest_code"]
                    and p999 <= LIMITS["baseline_photo_p999_code"])
                if not rows[name]["baseline_against_p9"]["within_limit"]:
                    raise ValueError(f"P19 zero-strength baseline differs from P9: {rows[name]['baseline_against_p9']}")
            difference = np.abs(rgb-baseline)*255.
            rows[name]["cases"][label] = dict(development=development_stats, finite=True,
                                              mean_absolute_code_difference=float(difference.mean()),
                                              p999_code_difference=float(np.percentile(difference, 99.9)))
            panels.append((f"{name} | {label}", rgb))
        write_pair(out / f"{name}_all_cases.jpg", panels, 3)
        write_pair(out / f"{name}_comparison.jpg", [panels[0], panels[4]], 2)
        rows[name]["elapsed_s"] = time.perf_counter()-started
        print(name, rows[name]["baseline_against_p9"],
              rows[name]["cases"]["both_medium"], flush=True)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checks-only", action="store_true")
    args = parser.parse_args()
    LOCAL.mkdir(parents=True, exist_ok=True)
    sources = verify_sources()
    started = time.perf_counter()
    model = AstiaLayers()
    checks = run_checks(model)
    checks.update(sources=sources, limits=LIMITS,
                  input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (ROOT / "profiles/fuji_astia_100f.json",
                                          ROOT / "scripts/poc/p9_reversal_light_table/reversal_physics.json")},
                  machine=dict(os=platform.platform(), python=platform.python_version(),
                               processor=platform.processor(), gpu_used=False),
                  spectral_discrimination=spectral_check(model))
    write_json(RESULT / "checks.json", checks)
    write_json(RESULT / "parameters.json", dict(
        provenance="Inferred prototype choices; strengths and Gaussian bands are not measured Astia parameters",
        candidates={k: asdict(v) for k, v in CANDIDATES.items()},
        auxiliary_sensitometry="Same-stock normalized removed-dye response as a finite-silver proxy; not a measurement",
        spatial_colour_action="Local; no MTF-derived diffusion coefficient",
        source_directions="RD49 printed page 17 section 3.2.3; schematic spectral bands from printed page 15 Fig.10"))
    print(json.dumps(checks, indent=1), flush=True)
    if not checks["all_within_limits"]:
        return 1
    if not args.checks_only:
        photos = run_photos(model)
        write_json(RESULT / "photos.json", dict(
            method="P19 five records, P18 three dye spectra and unchanged P9 light table",
            raw_directory=str(RAW_DIR), extra_grade="none, same input as P18",
            photos=photos, elapsed_s=time.perf_counter()-started,
            all_baselines_within_limits=all(r["baseline_against_p9"]["within_limit"] for r in photos.values())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
