"""Measure Negative Scan hue response for P16.

Input: current film profiles and the P6 default controls; synthetic Oklab rings.
Output: measurements in results/p16_hue_response and local figures in build/tmp/p16_hue_response.
Float64 host stages use the existing 360--840 nm, 1 nm model and direct scanner integral.
Oklab equations: Bjorn Ottosson, https://bottosson.github.io/posts/oklab/,
public-domain implementation constants (2021 revision). No film data is fitted.
"""

from __future__ import annotations

import json
import os
import platform
import sys
import time
import hashlib
from dataclasses import replace, asdict
from pathlib import Path

for name in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMBA_NUM_THREADS",
):
    os.environ[name] = "1"

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import psutil

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/poc/p6_mvp_gui"))
import mvp_pipeline as mp
import negative_scan as ns

OUT = ROOT / "build/tmp/p16_hue_response"
RESULTS = ROOT / "results/p16_hue_response"
M1 = np.array(
    [
        [0.4122214708, 0.5363325363, 0.0514459929],
        [0.2119034982, 0.6806995451, 0.1073969566],
        [0.0883024619, 0.2817188376, 0.6299787005],
    ]
)
M2 = np.array(
    [
        [0.2104542553, 0.7936177850, -0.0040720468],
        [1.9779984951, -2.4285922050, 0.4505937099],
        [0.0259040371, 0.7827717662, -0.8086757660],
    ]
)
HUES = np.arange(360, dtype=np.float64)
EVS = np.array([-3.0, 0.0, 3.0])
CHROMAS = np.array([0.02, 0.05, 0.08])
STOCKS = ("kodak_ektar_100", "kodak_portra_400", "kodak_gold_200", "fuji_c200")
# Numerical checks declared before the run. These are not look acceptance criteria.
TOLERANCES = {
    "oklab_roundtrip": 1e-12,
    "scanner_density_max": 0.002,
    "host_to_viewer_code_max": 0.002,
    "finite": True,
}
# Angles below this output chroma are retained in the CSV, but excluded from plots
# and sector summaries. The threshold is an analysis choice, not a look target.
MIN_HUE_CHROMA = 0.005


def ok(rgb: np.ndarray) -> np.ndarray:
    """Linear sRGB (including signed diagnostic values) to Oklab, float64."""
    return np.cbrt(np.asarray(rgb, dtype=np.float64) @ M1.T) @ M2.T


def unok(lab: np.ndarray) -> np.ndarray:
    """Oklab to linear sRGB, float64."""
    return ((lab @ np.linalg.inv(M2).T) ** 3) @ np.linalg.inv(M1).T


def decode(code: np.ndarray) -> np.ndarray:
    """sRGB code to linear sRGB."""
    return np.where(
        code <= 0.04045, code / 12.92, ((code + 0.055) / 1.055) ** 2.4
    )


def hue(lab: np.ndarray) -> np.ndarray:
    """Oklab hue angle, degrees."""
    return np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360


def angle(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Signed circular difference in degrees, range [-180, 180)."""
    return (a - b + 180) % 360 - 180


def host(model, image: np.ndarray, to_rgb: np.ndarray) -> tuple[dict, dict]:
    """Float64 point evaluator; direct scanner integral, existing inversion and OpenDRT."""
    n = model.negative
    q, stats = n.layer_exposure(image + n.options.scene_flare)
    record, above = n.negative_density(q)
    log_h = np.log10(q) + n.film.negative_criterion_log_h
    above_by_row = np.stack(
        [
            log_h[..., k] > curve.log_h[-1]
            for k, curve in enumerate(n.negative_curves)
        ],
        axis=-1,
    ).sum(axis=(1, 2))
    assert int(above_by_row.sum()) == above
    amounts, _ = n.table_amounts(record)
    density = (
        model.read.scan.apd(n.film.negative_spectral_density(amounts))
        - model.read.base
    )
    table_density = model.read.density(record)
    before_black = 0.18 * 10 ** model.positive_log(density)
    positive, info = model.positive(density, spatial=False)
    code = ns.dt.render_native("opendrt", positive, mp.fp.srgb_encode)
    stages = {
        "before_black": ok(before_black @ to_rgb.T),
        "positive": ok(positive @ to_rgb.T),
        "display": ok(decode(code)),
        "code": code,
        "q": q,
        "record": record,
        "density": density,
    }
    assert all(np.isfinite(v).all() for v in stages.values())
    return stages, {
        **stats,
        **info,
        "above_curve_end": above,
        "above_curve_end_by_row": above_by_row.tolist(),
        "scanner_table_max_density_error": float(
            np.max(np.abs(density - table_density))
        ),
        "positive_outside_srgb": int(
            ((positive @ to_rgb.T < 0) | (positive @ to_rgb.T > 1))
            .any(axis=-1)
            .sum()
        ),
    }


def main() -> None:
    started = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    pipe = mp.Pipeline()
    base = replace(
        mp.VIEWER_DEFAULTS, negative=STOCKS[0], scene_light="daylight"
    )
    c = pipe.colorimetry(base)
    to_rgb = (
        mp.fp.XYZ_TO_REC709
        @ mp.fp.bradford_matrix(c.ap1_to_xyz @ np.ones(3), mp.fp.XYZ_D65)
        @ c.ap1_to_xyz
    )
    to_ap1 = np.linalg.inv(to_rgb)
    rings = np.stack(
        [
            np.stack(
                [
                    np.full(360, 0.62),
                    chroma * np.cos(np.radians(HUES)),
                    chroma * np.sin(np.radians(HUES)),
                ],
                axis=-1,
            )
            for chroma in CHROMAS
        ]
    )
    rgb = unok(rings)
    assert rgb.min() >= 0 and rgb.max() <= 1, (rgb.min(), rgb.max())
    roundtrip = float(np.max(np.abs(ok(rgb) - rings)))
    assert roundtrip <= TOLERANCES["oklab_roundtrip"]
    # Append one neutral per row; rows are separate point tests, not a spatial image.
    input_ap1 = np.concatenate(
        [rgb @ to_ap1.T, np.full((3, 1, 3), 0.62**3)], axis=1
    )
    input_ap1 = np.concatenate([input_ap1 * 2**ev for ev in EVS], axis=0)
    arrays = {}
    records = {}
    display = {}
    for grade in ("default", "neutral"):
        s = (
            base
            if grade == "default"
            else replace(base, exposure_ev=0.0, contrast=0.0, saturation=1.0)
        )
        graded = mp.fp.fk.product_grade(
            input_ap1.astype(np.float32),
            float(s.exposure_ev),
            float(s.contrast),
            float(s.saturation),
        ).astype(np.float64)
        digital_code = ns.dt.render_native(
            "opendrt", graded, mp.fp.srgb_encode
        )
        digital = ok(decode(digital_code))
        arrays[f"{grade}__digital"] = digital
        display[f"{grade}__digital"] = digital_code
        for stock in STOCKS:
            settings = replace(s, negative=stock)
            model = pipe.negative_scan_model(settings)
            stages, stats = host(model, graded, to_rgb)
            viewer, _ = model.render(graded)
            error = float(np.max(np.abs(viewer - stages["code"])))
            assert error <= TOLERANCES["host_to_viewer_code_max"], error
            assert (
                stats["scanner_table_max_density_error"]
                <= TOLERANCES["scanner_density_max"]
            )
            key = f"{grade}__{stock}"
            for stage, values in stages.items():
                arrays[f"{key}__{stage}"] = values
            display[key] = stages["code"]
            records[key] = {
                **stats,
                "host_to_viewer_max_code_error": error,
                "gamma": model.gamma.tolist(),
                "stock_gamma": model.read.grey_gamma(
                    model.balance_light
                ).tolist(),
                "aim": model.aim.tolist(),
                "settings": asdict(settings),
            }
            variants = [
                ("medium_primaries", {"neg_scan_primaries": "film_primaries"})
            ]
            if stock == STOCKS[0]:
                variants += [
                    ("no_inhibition", {"inhibition_scale": 0.0}),
                    ("no_black", {"neg_scan_black": 0.0}),
                ]
            for variant, changes in variants:
                test = pipe.negative_scan_model(replace(settings, **changes))
                trial, trial_stats = host(test, graded, to_rgb)
                variant_key = (
                    f"{grade}__{variant}"
                    if stock == STOCKS[0]
                    else f"{key}__{variant}"
                )
                arrays[variant_key] = trial["display"]
                display[variant_key] = trial["code"]
                records[variant_key] = trial_stats
            print(key, "host/viewer", error, flush=True)

    summary = {
        "tolerances": TOLERANCES,
        "min_hue_chroma": MIN_HUE_CHROMA,
        "oklab_roundtrip_max": roundtrip,
        "machine": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "matplotlib": matplotlib.__version__,
            "cpu_threads": 1,
            "gpu_used": False,
        },
        "profile_sha256": {
            s: hashlib.sha256(
                (ROOT / "profiles" / f"{s}.json").read_bytes()
            ).hexdigest()
            for s in STOCKS
        },
        "source_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "hues_deg": HUES.tolist(),
        "exposure_ev": EVS.tolist(),
        "chroma": CHROMAS.tolist(),
        "input_oklab_L": 0.62,
        "records": records,
        "measurements": {},
    }
    rows = []
    for grade in ("default", "neutral"):
        reference = arrays[f"{grade}__digital"]
        for stock in STOCKS:
            key = f"{grade}__{stock}"
            output = arrays[f"{key}__display"]
            delta = angle(hue(output[:, :360]), hue(reference[:, :360]))
            # Subtract neutral a,b only for analysis; no rendered pixel is corrected.
            rel_out = output[:, :360, 1:] - output[:, 360:, 1:]
            rel_ref = reference[:, :360, 1:] - reference[:, 360:, 1:]
            centred = angle(
                np.degrees(np.arctan2(rel_out[..., 1], rel_out[..., 0])),
                np.degrees(np.arctan2(rel_ref[..., 1], rel_ref[..., 0])),
            )
            m = {
                "delta_h_mean_by_row": delta.mean(axis=1).tolist(),
                "delta_h_min_by_row": delta.min(axis=1).tolist(),
                "delta_h_max_by_row": delta.max(axis=1).tolist(),
                "neutral_oklab_by_row": output[:, 360].tolist(),
                "neutral_relative_delta_mean_by_row": centred.mean(
                    axis=1
                ).tolist(),
            }
            summary["measurements"][key] = m
            for row in range(9):
                for h in range(0, 360, 10):
                    rows.append(
                        [
                            grade,
                            stock,
                            EVS[row // 3],
                            CHROMAS[row % 3],
                            h,
                            delta[row, h],
                            centred[row, h],
                            *output[row, h],
                        ]
                    )
    # Sector statistics report circular hue differences only where both colours
    # have measurable chroma. They explain the sweep; no fit uses these values.
    sectors = {
        "orange_yellow_20_100": (20, 101),
        "blue_violet_220_290": (220, 291),
    }
    summary["sector_comparisons"] = {}
    for grade in ("default", "neutral"):
        ref = arrays[f"{grade}__digital"]
        keys = [f"{grade}__{s}__display" for s in STOCKS] + [
            f"{grade}__{v}"
            for v in ("no_inhibition", "no_black", "medium_primaries")
        ]
        keys += [f"{grade}__{s}__medium_primaries" for s in STOCKS[1:]]
        for key in keys:
            lab = arrays[key]
            delta = angle(hue(lab[:, :360]), hue(ref[:, :360]))
            valid = (
                np.linalg.norm(lab[:, :360, 1:], axis=-1) >= MIN_HUE_CHROMA
            ) & (np.linalg.norm(ref[:, :360, 1:], axis=-1) >= MIN_HUE_CHROMA)
            summary["sector_comparisons"][key] = {}
            for sector, (lo, hi) in sectors.items():
                values = []
                for row in (2, 5, 8):
                    values.append(
                        float(np.mean(delta[row, lo:hi][valid[row, lo:hi]]))
                    )
                summary["sector_comparisons"][key][sector] = values
    import csv

    with (RESULTS / "hue_response.csv").open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "grade",
                "stock",
                "ev",
                "chroma",
                "input_hue_deg",
                "display_delta_h_deg",
                "neutral_relative_delta_h_deg",
                "output_L",
                "output_a",
                "output_b",
            ]
        )
        writer.writerows(rows)
    np.savez(OUT / "stages.npz", **arrays)
    np.savez(OUT / "display.npz", **display)

    fig, axes = plt.subplots(3, 2, figsize=(14, 11))
    for row, ev in enumerate(EVS):
        idx = row * 3 + 2
        reference = arrays["default__digital"]
        for stock in STOCKS:
            lab = arrays[f"default__{stock}__display"]
            valid = (
                np.linalg.norm(lab[idx, :360, 1:], axis=-1) >= MIN_HUE_CHROMA
            ) & (
                np.linalg.norm(reference[idx, :360, 1:], axis=-1)
                >= MIN_HUE_CHROMA
            )
            delta = angle(hue(lab[idx, :360]), hue(reference[idx, :360]))
            axes[row, 0].plot(
                HUES,
                np.where(valid, delta, np.nan),
                label=stock.replace("kodak_", "").replace("fuji_", ""),
            )
        axes[row, 0].axhline(0, color="gray", lw=0.8)
        axes[row, 0].set(
            title=f"Display hue change vs same OpenDRT | scene EV {ev:+.0f}, C .08",
            ylabel="degrees",
            ylim=(-100, 100),
            xlim=(0, 360),
        )
        for name, label in (
            ("before_black", "Before black subtraction"),
            ("positive", "After black subtraction"),
            ("display", "After OpenDRT"),
        ):
            lab = arrays[f"default__kodak_ektar_100__{name}"]
            ref = (
                ok(
                    (
                        mp.fp.fk.product_grade(
                            input_ap1.astype(np.float32),
                            float(base.exposure_ev),
                            float(base.contrast),
                            float(base.saturation),
                        ).astype(np.float64)
                    )
                    @ to_rgb.T
                )
                if name != "display"
                else reference
            )
            axes[row, 1].plot(
                HUES,
                angle(hue(lab[idx, :360]), hue(ref[idx, :360])),
                label=label,
            )
        axes[row, 1].set(
            title=f"Ektar stages | scene EV {ev:+.0f}",
            ylabel="degrees",
            ylim=(-100, 100),
            xlim=(0, 360),
        )
        for ax in axes[row]:
            ax.grid(alpha=0.25)
            ax.legend(fontsize=8)
            ax.set_xlabel("input Oklab hue (degrees)")
    fig.tight_layout()
    fig.savefig(OUT / "hue_response.png", dpi=140)
    plt.close(fig)

    labels = [
        ("default__digital", "Digital / same OpenDRT"),
        *[(f"default__{s}", s) for s in STOCKS],
        ("default__no_inhibition", "Ektar / inhibition off (diagnostic)"),
        ("default__no_black", "Ektar / black subtraction off (diagnostic)"),
        ("default__medium_primaries", "Ektar / medium primaries (diagnostic)"),
    ]
    fig, axes = plt.subplots(len(labels), 1, figsize=(13, 11))
    for ax, (key, label) in zip(axes, labels):
        ax.imshow(
            display[key][[2, 5, 8], :360],
            aspect="auto",
            extent=(0, 360, 2.5, -0.5),
        )
        ax.set_yticks([0, 1, 2], ["-3 EV", "0 EV", "+3 EV"])
        ax.set_title(label, fontsize=10, loc="left")
        ax.set_xticks(np.arange(0, 361, 60))
    fig.suptitle(
        "Negative Scan | default grade | Oklab input L .62, C .08 | D55 scene",
        fontsize=13,
    )
    fig.tight_layout()
    fig.savefig(OUT / "sweep.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(12, 8))
    ref = arrays["default__digital"]
    for key, label in (
        ("kodak_ektar_100__display", "Current Ektar"),
        ("no_inhibition", "Inhibition off"),
        ("no_black", "Black subtraction off"),
        ("medium_primaries", "Shared medium primaries"),
    ):
        lab = arrays[f"default__{key}"]
        axes[0].plot(
            HUES, angle(hue(lab[5, :360]), hue(ref[5, :360])), label=label
        )
    axes[0].axhline(0, color="gray", lw=0.8)
    axes[0].set(
        title="Ektar: controlled comparisons | scene EV 0, input C .08",
        ylabel="Hue change vs digital (degrees)",
        xlim=(0, 360),
    )
    for row, label in ((3, "C .02"), (4, "C .05"), (5, "C .08")):
        lab = arrays["default__kodak_ektar_100__display"]
        axes[1].plot(
            HUES, angle(hue(lab[row, :360]), hue(ref[row, :360])), label=label
        )
    axes[1].set(
        title="Ektar: chroma dependence | scene EV 0",
        ylabel="Hue change vs digital (degrees)",
        xlim=(0, 360),
    )
    for ax in axes:
        ax.grid(alpha=0.25)
        ax.legend()
        ax.set_xlabel("Input Oklab hue (degrees)")
    fig.tight_layout()
    fig.savefig(OUT / "cause_comparison.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(
        5, 1, figsize=(8, 7), gridspec_kw={"height_ratios": [1, 1, 1, 1, 5]}
    )
    focus = [
        ("digital", "Digital / same OpenDRT"),
        ("kodak_ektar_100", "Ektar / current defaults"),
        ("no_inhibition", "Ektar / inhibition off"),
        ("medium_primaries", "Ektar / shared medium primaries"),
    ]
    for ax, (key, label) in zip(axes, focus):
        ax.imshow(
            display[f"default__{key}"][5:6, :360],
            aspect="auto",
            extent=(0, 360, 0, 1),
        )
        ax.set_title(label, fontsize=11, loc="left")
        ax.set_yticks([])
        ax.set_xticks([])
    for key, label in (
        ("kodak_ektar_100__display", "Current"),
        ("no_inhibition", "Inhibition off"),
        ("medium_primaries", "Shared primaries"),
    ):
        lab = arrays[f"default__{key}"]
        axes[4].plot(
            HUES, angle(hue(lab[5, :360]), hue(ref[5, :360])), label=label
        )
    axes[4].axhline(0, color="gray", lw=0.8)
    axes[4].set(
        xlim=(0, 360),
        xlabel="Input Oklab hue (degrees)",
        ylabel="Hue change (degrees)",
    )
    axes[4].grid(alpha=0.25)
    axes[4].legend(fontsize=9)
    fig.suptitle(
        "Negative Scan / D55 / default grade / scene EV 0 / C .08", fontsize=11
    )
    fig.tight_layout()
    fig.savefig(OUT / "review.png", dpi=140)
    plt.close(fig)
    summary["elapsed_seconds"] = time.perf_counter() - started
    summary["peak_working_set_bytes"] = (
        psutil.Process().memory_info().peak_wset
    )
    (RESULTS / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()
