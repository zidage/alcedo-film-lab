"""Digitize the four AF3-149E page 8 charts for P18.

Input: the hash-checked manufacturer PDF under build/tmp/p18_astia/sources/.
Output: an Astia profile and numerical extraction evidence. The PDF stays local.
Use float64, 256 samples per cubic segment, piecewise axis calibration through
the drawn grid, and linear resampling only within each drawn curve domain.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pymupdf

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[2]
sys.path.insert(0, str(ROOT / "scripts/poc/p9_reversal_light_table"))
import import_reversal_profiles as p9  # noqa: E402

STEM = "fuji_astia_100f"
LOCAL = ROOT / "build/tmp/p18_astia"
SOURCE = LOCAL / "sources/astia_100f_datasheet.pdf"
MANIFEST = SCRIPT_DIR / "sources.json"
RESULT = ROOT / "results/p18_astia_digitization/digitization.json"

# Positions are PDF points. Values come from the printed labels and grid.
# The MTF grid is not exactly affine in log space (residual up to 0.652 pt).
# Map between its actual grid lines, as for the other three charts.
CHARTS = {
    "characteristic": {
        "paths": {30: "red", 32: "green", 31: "blue"},
        "x": [(84.248, -3.5), (105.784, -3), (127.675, -2.5),
              (149.844, -2), (171.157, -1.5), (193.045, -1),
              (214.645, -.5), (236.532, 0), (258.132, .5), (280.008, 1)],
        "y": [(370.932, 0), (349.727, .5), (328.302, 1),
              (306.173, 1.5), (284.548, 2), (262.990, 2.5),
              (241.152, 3), (219.067, 3.5), (197.906, 4)],
        "grid_paths": [23, 24], "step": .01, "error_limit": .002,
    },
    "spectral_sensitivity": {
        "paths": {37: "cyan_forming_layer", 36: "magenta_forming_layer",
                  35: "yellow_forming_layer"},
        "x": [(347.992, 400), (407.443, 500), (466.325, 600), (525.181, 700)],
        "y": [(344.155, -1), (286.337, 0), (228.239, 1)],
        "grid_paths": [33, 34], "step": 1., "error_limit": .01,
    },
    "spectral_dye_density": {
        "paths": {47: "cyan_dye", 46: "magenta_dye", 45: "yellow_dye"},
        "x": [(348.573, 400), (408.024, 500), (466.905, 600), (525.763, 700)],
        "y": [(619.402, 0), (559.875, .5), (500.347, 1)],
        "grid_paths": [43, 44], "step": 1., "error_limit": .002,
    },
    "modulation_transfer": {
        "paths": {42: "all_layers"},
        "x": [(89.279, 1), (144.800, 5), (168.092, 10),
              (192.351, 20), (222.612, 50), (246.154, 100), (270.347, 200)],
        "y": [(487.871, 100), (499.657, 70), (511.410, 50),
              (528.164, 30), (542.383, 20), (566.422, 10),
              (578.174, 7), (590.177, 5), (606.430, 3), (620.400, 2)],
        "grid_paths": [39, 40], "step": 1., "log": True, "error_limit": .002,
    },
}
FILM = dict(
    name="Fujichrome Astia 100F", iso=100,
    document="FUJIFILM Product Information Bulletin AF3-149E (EIGI-03.11-HB), page 8",
    relative_sensitivity=False,
    conditions=dict(process="E-6/CR-56", exposure="Daylight, 1/50 second",
                    densitometry="Fuji FAD-30S (Status A)"),
    criterion=dict(density=1., above_dmin=True, text="1.0 above D-min",
                   sensitivity_definition="Reciprocal radiant exposure in J/cm^2"),
)


def write_json(path: Path, value: dict) -> None:
    """Write reproducible JSON with LF line endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8", newline="\n")


def checked_source(fetch: bool = False) -> dict:
    """Fetch only on request, and reject a changed manufacturer document."""
    source = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if fetch and not SOURCE.exists():
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(source["url"], headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=120) as response:
            SOURCE.write_bytes(response.read())
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest != source["sha256"]:
        raise ValueError(f"Astia PDF SHA-256 {digest}, expected {source['sha256']}")
    return source


def axis(values: np.ndarray, pairs: list, logarithmic: bool = False) -> np.ndarray:
    """Map PDF coordinates through grid knots; extend the edge axis interval.

    Axis intervals beyond a labeled tick map drawn points only. This does not
    extend any film curve beyond its drawn domain.
    """
    pairs = np.array(sorted(pairs), dtype=np.float64)
    xp, yp = pairs.T
    if logarithmic:
        yp = np.log10(yp)
    index = np.clip(np.searchsorted(xp, values) - 1, 0, len(xp) - 2)
    result = yp[index] + (values - xp[index]) * np.diff(yp)[index] / np.diff(xp)[index]
    return 10. ** result if logarithmic else result


def extract_profile() -> tuple[dict, dict]:
    """Extract Astia data without reading any upstream profile values."""
    source = checked_source()
    with pymupdf.open(SOURCE) as document:
        page = document[7]
        drawings = page.get_drawings()
        page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(str(LOCAL / "page8.png"))
    charts, evidence, raw = {}, {}, {}
    for name, spec in CHARTS.items():
        logarithmic = spec.get("log", False)
        segments = p9.dk.straight_segments([drawings[i] for i in spec["grid_paths"]])
        residual = []
        for dimension in (0, 1):
            positions = [s[dimension] for s in segments
                         if abs(s[dimension] - s[dimension + 2]) < .001]
            residual += [min(abs(p - v) for p in positions) for v, _ in spec["xy"[dimension]]]
        if max(residual) > .002:
            raise ValueError(f"{name}: axis knot is not on the PDF grid: {max(residual)} pt")
        curves, records = {}, {}
        for path_id, label in spec["paths"].items():
            drawing = drawings[path_id]
            if drawing["type"] != "s" or not any(i[0] == "c" for i in drawing["items"]):
                raise ValueError(f"{name}, {label}: source path is not a stroked curve")
            evaluated = []
            for samples in (128, 256):
                previous_samples = p9.dk.BEZIER_SAMPLES
                try:
                    p9.dk.BEZIER_SAMPLES = samples
                    polylines, nodes = p9.dk.path_to_polylines(drawing)
                finally:
                    p9.dk.BEZIER_SAMPLES = previous_samples
                if len(polylines) != 1:
                    raise ValueError(f"{name}, {label}: expected one continuous path")
                points = polylines[0]
                mapped = np.stack([axis(points[:, 0], spec["x"], logarithmic),
                                   axis(points[:, 1], spec["y"], logarithmic)], axis=1)
                if name == "modulation_transfer":
                    mapped[:, 1] /= 100.
                if np.any(np.diff(mapped[:, 0]) <= 0):
                    raise ValueError(f"{name}, {label}: wavelength or exposure does not increase")
                evaluated.append(mapped)
            coarse, dense = evaluated
            convergence = float(np.abs(np.interp(dense[:, 0], *coarse.T) - dense[:, 1]).max())
            if convergence > .001:
                raise ValueError(f"{name}, {label}: cubic sampling error {convergence} > .001")
            grid, values, _ = p9.dk.resample(dense, spec["step"])
            rounded = np.round(values, 5)
            inside = (dense[:, 0] >= grid[0]) & (dense[:, 0] <= grid[-1])
            error = float(np.abs(np.interp(dense[inside, 0], grid, rounded) - dense[inside, 1]).max())
            if error > spec["error_limit"]:
                raise ValueError(f"{name}, {label}: resampling error {error} > {spec['error_limit']}")
            curves[label] = {"x": grid.round(6).tolist(), "y": rounded.tolist()}
            records[label] = dict(path_id=path_id, stroke_rgb=drawing["color"],
                                  dashes=drawing["dashes"], drawn_domain=dense[[0, -1], 0].tolist(),
                                  sampled_domain=grid[[0, -1]].tolist(),
                                  cubic_sampling_difference=convergence,
                                  resampling_difference=error, resampling_limit=spec["error_limit"])
            raw[label] = nodes
        charts[name] = curves
        evidence[name] = dict(axis_knot_pdf_difference_pt=max(residual),
                              axis_knot_limit_pt=.002, axes={k: spec[k] for k in ("x", "y")},
                              curves=records)
    provenance = ("digitized point: this lab extracted AF3-149E page 8 PDF cubic paths; "
                  "256 samples per segment, piecewise calibration through printed grid lines, "
                  "linear resampling, no smoothing, no curve extrapolation; see P18")
    profile = p9.build_profile(STEM, FILM, charts, provenance,
                               "New digitization from the manufacturer chart, not derived from Fotufilm. "
                               "Lab-authored extraction and annotations: GPL-3.0-only. "
                               "Manufacturer data rights remain with Fujifilm; no redistribution license "
                               "is stated for the PDF, which is not distributed.")
    # The sheet defines 1/(J/cm^2), unlike the reference evaluator's cm^2/erg.
    # 1 J = 10^7 erg; retain chart readings and state the unit conversion.
    sensitivity = profile["charts"]["spectral_sensitivity"]
    sensitivity["y_quantity"] = "log10_sensitivity_cm2_per_J"
    sensitivity["reference_unit_conversion"] = "Subtract 7 from log10 sensitivity for cm^2/erg; relative channel levels unchanged."
    for name, chart in profile["charts"].items():
        chart["page"] = 8
        chart["chart_number"] = {"characteristic": 20, "spectral_sensitivity": 21,
                                  "modulation_transfer": 22, "spectral_dye_density": 23}[name]
        chart["source_sha256"] = source["sha256"]
    profile["charts"]["spectral_dye_density"]["conditions"] = {
        "exposure": "Separated Light", "process": "E-6/CR-56",
        "quantity": "Spectral diffuse density; published peaks approximately 1; no rescaling"}
    profile["charts"]["modulation_transfer"]["conditions"] = {
        "exposure": "Daylight", "process": "E-6/CR-56"}
    profile["inferred_rules"] += [
        "reference_sensitivity_units: J/cm^2 to erg/cm^2, subtract 7 in log10",
        "sensitivity_outside_published_domain: zero (existing reference evaluator)",
        "density_outside_published_domain: existing viewer gaussian_tail rule; reference evaluator hold is a separate explicit option",
        "characteristic_outside_published_domain: hold nearest endpoint (existing reversal model)",
        "daylight_reversal_balance: existing D55 grey anchor remains; no chart-based colour correction",
    ]
    write_json(LOCAL / "raw_path_nodes.json", raw)
    return profile, dict(source=source, charts=evidence,
                         label_rule="Printed red/green/blue strokes and legend; cyan/magenta/yellow dye strokes; one MTF curve.",
                         float_dtype="float64", cubic_samples=256,
                         cubic_sampling_limit=.001,
                         inferred_rules=profile["inferred_rules"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    checked_source(args.fetch)
    profile, evidence = extract_profile()
    write_json(ROOT / f"profiles/{STEM}.json", profile)
    catalog_path = ROOT / "scripts/poc/p9_reversal_light_table/reversal_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog["films"][STEM].update(
        source="lab_astia", document=FILM["document"], relative_sensitivity=False,
        mtf_curves=1, inferred_rules=profile["inferred_rules"])
    write_json(catalog_path, catalog)
    write_json(RESULT, evidence)
    print(json.dumps({k: {n: c["sampled_domain"] for n, c in v["curves"].items()}
                      for k, v in evidence["charts"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
