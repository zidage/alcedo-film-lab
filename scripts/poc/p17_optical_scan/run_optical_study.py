"""P17 measurements: optical Negative Scan on colour sweeps and optional RAW photos.

Inputs: existing P6 profiles/tables and private RAWs; output metrics in results/p17_optical_scan,
local figures and photos in build/tmp/p17_optical_scan. No viewer defaults change.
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
import hashlib
import json
import platform
import sys
import time
from dataclasses import replace, asdict
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont
from scipy.optimize import least_squares
import psutil

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "scripts/poc/p16_hue_response"))
import optical_scan as optical
import hue_response as hr

mp = optical.mp
ns = optical.ns
OUT = ROOT / "build/tmp/p17_optical_scan"
RESULTS = ROOT / "results/p17_optical_scan"
STOCKS = (
    "kodak_ektar_100",
    "kodak_portra_400",
    "kodak_gold_200",
    "kodak_5207",
)
METHODS = ("current", "shared_matrix", "separated_linear", "optical_spectral")
HUES = np.arange(360.0)
EVS = np.array([-3.0, 0.0, 3.0])
CHROMAS = np.array([0.02, 0.05, 0.08])
TOLERANCES = {
    "scanner_inverse_density": 1e-8,
    "scanner_inverse_amount": 1e-6,
    "grey_ap1": 1e-9,
    "black_ap1": 1e-12,
    "exposure_homogeneity_relative": 1e-8,
    "spectral_moment_relative": optical.MOMENT_TOLERANCE,
    "batch_code_difference": 1e-6,
    "spectral_nonnegative": 0.0,
}
RAW = Path(
    "D:/Projects/pu-erh_lab/alcedo_studio/tests/resources/sample_images/raw"
)
PHOTOS = [
    RAW / "portrait/P1031513.RW2",
    RAW / "signature_edits/se357.cr2",
    RAW / "signature_edits/se274.dng",
    RAW / "night/P1031516.RW2",
]


class Study:
    def __init__(self) -> None:
        self.pipeline = mp.Pipeline()
        self.media = {}
        self.models = {}

    def model(self, settings):
        key = (settings.negative, settings.scene_light)
        if key not in self.models:
            self.models[key] = self.pipeline.negative_scan_model(settings)
        return self.models[key]

    def medium(self, stock):
        import scan_generic

        name = mp.CATALOG["negatives"][stock]["medium"].lower()
        if name not in self.media:
            models = []
            for s in scan_generic.POOLS[name]:
                light = (
                    "tungsten"
                    if mp.CATALOG["negatives"][s].get("exposure_kelvin", 5500)
                    < 4500
                    else "daylight"
                )
                models.append(
                    self.model(
                        replace(
                            mp.VIEWER_DEFAULTS, negative=s, scene_light=light
                        )
                    )
                )
            self.media[name] = optical.derive_medium(models)
        return self.media[name]

    def render(self, graded, settings, methods=METHODS):
        model = self.model(settings)
        record, stats = model.negative.negative_image(
            np.asarray(graded, dtype=np.float32)
        )
        density = model.read.density(record)
        positive, info = model.positive(density, spatial=False)
        code = {}
        result = {**stats, **info}
        if "current" in methods:
            code["current"] = ns.dt.render_native(
                "opendrt", positive, mp.fp.srgb_encode
            )
        medium = self.medium(settings.negative)
        candidate = optical.OpticalScan(model, medium)
        if "shared_matrix" in methods:
            matrix = self.pipeline.negative_scan_medium(settings)["matrix"]
            ap1 = positive @ matrix.T
            result["shared_matrix_ap1_below_zero"] = int(
                (ap1 < 0).any(axis=-1).sum()
            )
            code["shared_matrix"] = ns.dt.render_native(
                "opendrt", np.maximum(ap1, 0), mp.fp.srgb_encode
            )
        if "separated_linear" in methods:
            amounts, _ = model.negative.table_amounts(record)
            separated = candidate.positive_from_amounts(amounts)
            matrix = self.pipeline.negative_scan_medium(settings)["matrix"]
            ap1 = separated @ matrix.T
            result["separated_linear_ap1_below_zero"] = int(
                (ap1 < 0).any(axis=-1).sum()
            )
            code["separated_linear"] = ns.dt.render_native(
                "opendrt", np.maximum(ap1, 0), mp.fp.srgb_encode
            )
        if "optical_spectral" in methods:
            code["optical_spectral"], result["optical"] = (
                candidate.render_record(record)
            )
        for key, values in code.items():
            if not np.isfinite(values).all():
                raise FloatingPointError(f"{key} output is not finite")
        return code, result


def check_model(study: Study, stock: str) -> dict:
    s = replace(mp.VIEWER_DEFAULTS, negative=stock, scene_light="daylight")
    model = study.model(s)
    candidate = optical.OpticalScan(model, study.medium(stock))
    neutral = candidate.positive_from_amounts(
        optical.grey_amount(model, 0.18)[None]
    )
    grey, grey_info = candidate.medium.decoder.decode(neutral)
    black, _ = candidate.medium.decoder.decode(
        candidate.positive_from_amounts(np.zeros((1, 3)))
    )
    grey_error = float(np.abs(grey - 0.18).max())
    black_error = float(np.abs(black).max())
    assert grey_error <= TOLERANCES["grey_ap1"], grey_error
    assert black_error <= TOLERANCES["black_ap1"], black_error

    # Invert the nonlinear scanner integral using the actual per-stock dye spectra.
    # This verifies why the simulator can use its known amounts directly.
    rng = np.random.default_rng(17)
    grid = model.negative.density_grid
    amounts = np.stack([rng.uniform(g[0], g[-1], 24) for g in grid], axis=1)
    scan = model.read.scan
    dyes = model.negative.film.negative_dyes[:, scan.apd_nodes]
    base = model.negative.film.negative_dmin[scan.apd_nodes]

    def forward(a):
        t = 10 ** (-base - a @ dyes)
        return -np.log10((scan.apd_weights @ t) / scan.apd_weights.sum(axis=1))

    def jacobian(a):
        t = 10 ** (-base - a @ dyes)
        return (
            (scan.apd_weights * t) @ dyes.T / (scan.apd_weights @ t)[:, None]
        )

    recovered = []
    density_errors = []
    for a in amounts:
        reading = forward(a)
        fit = least_squares(
            lambda v: forward(v) - reading,
            np.full(3, 0.5),
            jac=jacobian,
            bounds=(0, np.inf),
            gtol=1e-13,
            xtol=1e-13,
            ftol=1e-13,
            max_nfev=100,
        )
        if not fit.success:
            raise RuntimeError(f"scanner inverse: {fit.message}")
        recovered.append(fit.x)
        density_errors.append(np.abs(forward(fit.x) - reading).max())
    amount_error = float(np.abs(np.array(recovered) - amounts).max())
    density_error = float(max(density_errors))
    assert amount_error <= TOLERANCES["scanner_inverse_amount"], amount_error
    assert (
        density_error <= TOLERANCES["scanner_inverse_density"]
    ), density_error

    response = np.array(
        [[0.12, 0.18, 0.25], [0.2, 0.14, 0.11], [0.18, 0.18, 0.18]]
    )
    ap1, _ = candidate.medium.decoder.decode(response)
    doubled, _ = candidate.medium.decoder.decode(response * 2)
    scale_error = float(
        np.max(np.abs(doubled - 2 * ap1)) / np.max(np.abs(2 * ap1))
    )
    assert (
        scale_error <= TOLERANCES["exposure_homogeneity_relative"]
    ), scale_error
    individually, _ = candidate.medium.decoder.decode(response, batch_size=1)
    code = ns.dt.render_native("opendrt", ap1, mp.fp.srgb_encode)
    code_one = ns.dt.render_native("opendrt", individually, mp.fp.srgb_encode)
    batch_error = float(np.abs(code - code_one).max())
    assert batch_error <= TOLERANCES["batch_code_difference"], batch_error
    return {
        "grey_ap1_max_error": grey_error,
        "black_ap1_max_error": black_error,
        "scanner_inverse_max_density_error": density_error,
        "scanner_inverse_max_amount_error": amount_error,
        "homogeneity_relative_error": scale_error,
        "batch_code_max_difference": batch_error,
        "optical_scale": candidate.scale.tolist(),
        "grey_moment_info": grey_info,
        "settings": asdict(s),
    }


def sweep(study: Study) -> dict:
    settings = replace(
        mp.VIEWER_DEFAULTS, negative=STOCKS[0], scene_light="daylight"
    )
    c = study.pipeline.colorimetry(settings)
    to_rgb = (
        mp.fp.XYZ_TO_REC709
        @ mp.fp.bradford_matrix(c.ap1_to_xyz @ np.ones(3), mp.fp.XYZ_D65)
        @ c.ap1_to_xyz
    )
    rings = np.stack(
        [
            np.stack(
                [
                    np.full(360, 0.62),
                    chroma * np.cos(np.radians(HUES)),
                    chroma * np.sin(np.radians(HUES)),
                ],
                axis=1,
            )
            for chroma in CHROMAS
        ]
    )
    rgb = hr.unok(rings)
    assert rgb.min() >= 0 and rgb.max() <= 1
    ap1 = np.concatenate(
        [rgb @ np.linalg.inv(to_rgb).T, np.full((3, 1, 3), 0.62**3)], axis=1
    )
    ap1 = np.concatenate([ap1 * 2**ev for ev in EVS], axis=0)
    graded = mp.fp.fk.product_grade(
        ap1.astype(np.float32),
        float(settings.exposure_ev),
        float(settings.contrast),
        float(settings.saturation),
    )
    digital = ns.dt.render_native("opendrt", graded, mp.fp.srgb_encode)
    output = {"digital": digital}
    results = {}
    for stock in STOCKS:
        t = time.perf_counter()
        codes, info = study.render(graded, replace(settings, negative=stock))
        results[stock] = {"run": info, "methods": {}}
        ref = hr.ok(hr.decode(digital))
        for method, code in codes.items():
            output[f"{stock}__{method}"] = code
            lab = hr.ok(hr.decode(code))
            delta = hr.angle(hr.hue(lab[:, :360]), hr.hue(ref[:, :360]))
            valid = (np.linalg.norm(lab[:, :360, 1:], axis=-1) >= 0.005) & (
                np.linalg.norm(ref[:, :360, 1:], axis=-1) >= 0.005
            )
            summary = {}
            for name, (lo, hi) in {
                "orange_yellow": (20, 101),
                "blue_violet": (220, 291),
            }.items():
                summary[name] = [
                    float(np.mean(delta[r, lo:hi][valid[r, lo:hi]]))
                    for r in [2, 5, 8]
                ]
            summary["neutral_oklab"] = lab[:, 360].tolist()
            results[stock]["methods"][method] = summary
        print(
            "sweep",
            stock,
            "seconds",
            round(time.perf_counter() - t, 2),
            info.get("optical"),
            flush=True,
        )
    np.savez(OUT / "sweeps.npz", **output)
    fig, axes = plt.subplots(5, 1, figsize=(9, 7))
    for ax, (key, title) in zip(
        axes,
        [
            ("digital", "Digital / same OpenDRT"),
            *[(f"kodak_ektar_100__{m}", m) for m in METHODS],
        ],
    ):
        ax.imshow(
            output[key][[2, 5, 8], :360],
            aspect="auto",
            extent=(0, 360, 2.5, -0.5),
        )
        ax.set_yticks([0, 1, 2], ["-3 EV", "0 EV", "+3 EV"])
        ax.set_title(title, loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "hue_sweep.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(3, 1, figsize=(9, 9))
    for row, ev in enumerate(EVS):
        idx = row * 3 + 2
        for method in METHODS:
            lab = hr.ok(hr.decode(output[f"kodak_ektar_100__{method}"]))
            ref = hr.ok(hr.decode(digital))
            valid = (np.linalg.norm(lab[idx, :360, 1:], axis=-1) >= 0.005) & (
                np.linalg.norm(ref[idx, :360, 1:], axis=-1) >= 0.005
            )
            delta = hr.angle(hr.hue(lab[idx, :360]), hr.hue(ref[idx, :360]))
            axes[row].plot(HUES, np.where(valid, delta, np.nan), label=method)
        axes[row].axhline(0, color="gray", lw=0.8)
        axes[row].set_title(f"Ektar / scene EV {ev:+.0f} / input C .08")
        axes[row].set(
            xlim=(0, 360),
            ylabel="Hue change (degrees)",
            xlabel="Input Oklab hue (degrees)",
        )
        axes[row].grid(alpha=0.25)
        axes[row].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "hue_change.png", dpi=150)
    plt.close(fig)
    return results


def photos(study: Study) -> dict:
    results = {}
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 22)
    for photo in PHOTOS:
        t = time.perf_counter()
        initial = replace(mp.VIEWER_DEFAULTS, negative=STOCKS[0])
        settings = mp.resolve_as_shot(initial, photo)
        ap1, decode = mp.decode_raw(
            photo, study.pipeline.colorimetry(settings), 2048
        )
        graded = mp.fp.fk.product_grade(
            ap1,
            float(settings.exposure_ev),
            float(settings.contrast),
            float(settings.saturation),
        )
        results[photo.name] = {
            "decode": decode,
            "settings": asdict(settings),
            "stocks": {},
        }
        tiles = []
        for stock in ("kodak_ektar_100", "kodak_portra_400"):
            codes, info = study.render(
                graded,
                replace(settings, negative=stock),
                methods=("current", "optical_spectral"),
            )
            results[photo.name]["stocks"][stock] = info
            for method, code in codes.items():
                path = OUT / "photos" / f"{photo.stem}__{stock}__{method}.jpg"
                image = Image.fromarray(
                    np.uint8(np.clip(code, 0, 1) * 255 + 0.5)
                )
                image.save(path, quality=94)
                image.thumbnail((800, 800), Image.Resampling.LANCZOS)
                tiles.append(
                    (f"{stock.replace('kodak_','')} / {method}", image)
                )
        height = max(i.height for _, i in tiles)
        sheet = Image.new("RGB", (1600, 2 * (height + 36)), (30, 30, 30))
        draw = ImageDraw.Draw(sheet)
        for index, (label, image) in enumerate(tiles):
            x, y = index % 2 * 800, index // 2 * (height + 36)
            sheet.paste(image, (x + (800 - image.width) // 2, y + 36))
            draw.text((x + 8, y + 6), label, font=font, fill=(240, 240, 240))
        sheet.save(
            OUT / "photos" / f"{photo.stem}__comparison.jpg", quality=94
        )
        results[photo.name]["seconds"] = time.perf_counter() - t
        print(
            "photo",
            photo.name,
            "seconds",
            round(time.perf_counter() - t, 2),
            flush=True,
        )
        (OUT / "photo_records.json").write_text(
            json.dumps(results, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--photos", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "photos").mkdir(exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    study = Study()
    start = time.perf_counter()
    results = {
        "tolerances": TOLERANCES,
        "sources": {
            "model_sha256": hashlib.sha256(
                Path(optical.__file__).read_bytes()
            ).hexdigest(),
            "study_sha256": hashlib.sha256(
                Path(__file__).read_bytes()
            ).hexdigest(),
        },
        "machine": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "threads": 1,
            "gpu": False,
        },
        "checks": {},
    }
    for stock in STOCKS:
        results["checks"][stock] = check_model(study, stock)
        print(
            "checks",
            stock,
            "grey",
            results["checks"][stock]["grey_ap1_max_error"],
            "scanner inverse",
            results["checks"][stock]["scanner_inverse_max_amount_error"],
            flush=True,
        )
    results["sweeps"] = sweep(study)
    results["media"] = {k: v.derivation for k, v in study.media.items()}
    if args.photos:
        photos(study)
    audit = {}
    for stock, entry in mp.CATALOG["negatives"].items():
        profile = json.loads(
            (ROOT / "profiles" / f"{stock}.json").read_text(encoding="utf-8")
        )
        dyes = profile["charts"]["spectral_dye_density"]["curves"]
        audit[stock] = {
            "material": profile["material"],
            "source_document": profile["source_document"],
            "published_dyes_catalog": entry["published_dyes"],
            "dye_curves": list(dyes),
            "isolated_dye_spectra_available": all(
                f"{d}_dye" in dyes for d in ("cyan", "magenta", "yellow")
            ),
            "characteristic_channels": list(
                profile["charts"]["characteristic"]["curves"]
            ),
            "sensitivity_layers": list(
                profile["charts"]["spectral_sensitivity"]["curves"]
            ),
            "profile_sha256": hashlib.sha256(
                (ROOT / "profiles" / f"{stock}.json").read_bytes()
            ).hexdigest(),
        }
    (RESULTS / "profile_data_audit.json").write_text(
        json.dumps(audit, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    results["elapsed_seconds"] = time.perf_counter() - start
    results["peak_working_set_bytes"] = (
        psutil.Process().memory_info().peak_wset
    )
    (RESULTS / "study.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        "complete",
        results["elapsed_seconds"],
        results["peak_working_set_bytes"],
        flush=True,
    )


if __name__ == "__main__":
    main()
