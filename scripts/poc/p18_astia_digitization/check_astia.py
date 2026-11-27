"""Compare P18 with the previous Astia data and verify the light-table path.

Input: --previous-profile (Fotufilm-derived profile), current profile, P0-P2
tables, and the existing AP1 photograph arrays. Output: numerical evidence in
results/p18_astia_digitization/ and local plots and photo sheets in build/tmp/.
The comparison has no real-film accuracy target. P9 numerical limits are reused.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from digitize_astia import LOCAL, ROOT, STEM, extract_profile, write_json

sys.path.insert(0, str(ROOT / "scripts/poc/p9_reversal_light_table"))
import check_reversal_film as checks  # noqa: E402
import import_reversal_profiles as p9  # noqa: E402
import reversal_film as rf  # noqa: E402
import render_p9_review as review  # noqa: E402

RESULT = ROOT / "results/p18_astia_digitization/checks.json"
PHOTOS = ("se275", "se228", "leica_m11", "P1031516")


def comparisons(previous: dict, current: dict) -> dict:
    """Record differences only on common support, without changing either data set."""
    out = {}
    figure, axes = plt.subplots(2, 2, figsize=(14, 9))
    for ax, name in zip(axes.flat, current["charts"]):
        chart = current["charts"][name]
        old = previous["charts"].get(name, {}).get("curves", {})
        rows = {}
        published = [(label, curve) for label, curve in chart["curves"].items()
                     if label not in ("midscale_neutral", "minimum_density")]
        for color, (label, curve) in zip(("tab:red", "tab:green", "tab:blue"), published):
            ax.plot(curve["x"], curve["y"], color=color, label=label)
            rows[label] = dict(new_domain=[curve["x"][0], curve["x"][-1]])
            if label in old:
                ax.plot(old[label]["x"], old[label]["y"], "--", color=color, alpha=.65)
                rows[label].update(
                    old_domain=[old[label]["x"][0], old[label]["x"][-1]],
                    difference=p9.difference(curve, old[label]))
        if name == "characteristic":
            ax.set_xlim(-3.5, 1.1)
        ax.set_title(name + " (solid: P18, dashed: previous)")
        ax.set_xlabel(chart["x_quantity"])
        ax.set_ylabel(chart["y_quantity"])
        ax.grid(alpha=.2)
        ax.legend(fontsize=7)
        out[name] = rows
    figure.tight_layout()
    figure.savefig(LOCAL / "curve_comparison.png", dpi=150)
    plt.close(figure)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-profile", type=Path, required=True)
    args = parser.parse_args()
    previous = json.loads(args.previous_profile.read_text(encoding="utf-8"))
    current, extraction = extract_profile()
    stored = json.loads((ROOT / f"profiles/{STEM}.json").read_text(encoding="utf-8"))
    if current != stored:
        raise ValueError("Stored Astia profile differs from the manufacturer extraction")
    result = dict(
        machine=dict(system=platform.platform(), processor=platform.processor(),
                     python=platform.python_version(), gpu_used=False),
        previous_profile_sha256=hashlib.sha256(args.previous_profile.read_bytes()).hexdigest(),
        limits=checks.LIMITS, extraction=extraction,
        source_comparison=comparisons(previous, current), photos={},
    )
    # Isolate each previous profile in memory. No source file is replaced.
    rf.p0.PROFILE_OVERRIDES[STEM] = previous
    try:
        old_model = rf.ReversalPreview(rf.reversal_options(STEM, physics={}))
    finally:
        rf.p0.PROFILE_OVERRIDES.pop(STEM)
    model = rf.ReversalPreview(rf.reversal_options(STEM))
    result["neutral_ramp"] = checks.neutral_ramp(model)
    clear = model.display_linear(model.print_dmin_xyz()[None])[0]
    result["clear_film_white"] = dict(largest_difference=float(np.abs(clear - 1.).max()),
                                      within_limit=bool(np.abs(clear - 1.).max() <= 1e-6))
    result["light_table_interpolation"] = checks.table_against_integral(model)
    result["extreme_input"] = checks.extreme_input(model)
    result["dye_curve_info"] = model.dye_curve_info
    # Verify the unit path against the same profile expressed in cm^2/erg.
    import copy
    converted = copy.deepcopy(current)
    sensitivity = converted["charts"]["spectral_sensitivity"]
    sensitivity["y_quantity"] = "log10_sensitivity_cm2_per_erg"
    for curve in sensitivity["curves"].values():
        curve["y"] = (np.array(curve["y"]) - 7.).tolist()
    rf.p0.PROFILE_OVERRIDES[STEM] = converted
    try:
        reference = rf.p0.ReferenceModel(options=model.film.options, rule="projected")
    finally:
        rf.p0.PROFILE_OVERRIDES.pop(STEM)
    unit_error = float(np.abs(reference.w_negative - model.film.w_negative).max()
                       / np.abs(reference.w_negative).max())
    result["sensitivity_unit_conversion"] = dict(relative_difference=unit_error,
                                                  limit=1e-12, within_limit=unit_error <= 1e-12)
    for name in PHOTOS:
        ap1 = review.read_input(name)
        before, _ = old_model.render(ap1)
        after, _ = model.render(ap1)
        finite = bool(np.isfinite(after).all())
        difference = np.abs(after - before) * 255.
        result["photos"][name] = dict(
            ap1_shape=list(ap1.shape), dtype=str(ap1.dtype),
            input_sha256=hashlib.sha256(ap1.tobytes()).hexdigest(), finite=finite,
            within_0_1=bool(((after >= 0) & (after <= 1)).all()),
            mean_absolute_code_difference=float(difference.mean()),
            p999_code_difference=float(np.percentile(difference, 99.9)),
            largest_code_difference=float(difference.max()),
        )
        review.write_sheet(LOCAL / f"{name}_comparison.jpg",
                           [(f"{name} | previous Fotufilm data", before),
                            (f"{name} | P18 manufacturer data", after)], 2)
        print(name, result["photos"][name], flush=True)
    result["all_within_limits"] = all(result[k]["within_limit"] for k in (
        "neutral_ramp", "clear_film_white", "light_table_interpolation",
        "extreme_input", "sensitivity_unit_conversion")) and all(
            p["finite"] and p["within_0_1"] for p in result["photos"].values())
    write_json(RESULT, result)
    print(json.dumps({k: result[k] for k in ("neutral_ramp", "clear_film_white",
                     "light_table_interpolation", "extreme_input", "sensitivity_unit_conversion",
                     "all_within_limits")}, indent=1))
    return 0 if result["all_within_limits"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
