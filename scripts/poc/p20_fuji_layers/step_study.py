"""P20 product form: the step count of rule 'fixed_development_steps' and the effect of rule 'auxiliary_band_support'.

Input: the four P20 materials with the options of the product resources (P6 light_table_options,
scene light 'reference', which is D55). Output: results/p20_fuji_layers/product_steps.json.
Step: P20 report, section 9. CPU only, one process.

Checks, each limit declared here before the run:
| Check | Comparison rule | Limit |
| Steps | product_form.develop_product (float32, N steps) against the converged float64 P20 evaluator of the same model, on product_form.check_inputs: largest removed-dye difference | STEP_LIMIT, 2e-5 |
| Band support | The 18 % D55 grey and 4096 random AP1 colours: the records of ProductLayers (bands cut at AUXILIARY_SUPPORT_SIGMA) against FujiLayers (full bands), both converged float64: largest removed-dye difference | BAND_SUPPORT_LIMIT, 1e-3 |
| Neutral | The neutral ramp of check_inputs, with the selected steps: largest difference of the product form from the record at strength 0 | 2e-5 |
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "poc" / "p6_mvp_gui"))
import mvp_pipeline as mp  # noqa: E402

sys.path.insert(0, str(SCRIPT_DIR))
import product_form as pf  # noqa: E402
from fuji_layers import FujiLayers, TOPOLOGIES  # noqa: E402
from astia_layers import LayerParameters  # noqa: E402

RESULT = ROOT / "results" / "p20_fuji_layers" / "product_steps.json"
BAND_SUPPORT_LIMIT = 1e-3
NEUTRAL_LIMIT = 2e-5
MAX_STUDY_STEPS = 32


def product_options(stock: str):
    settings = mp.RenderSettings(method="light_table", reversal=stock, scene_light="reference")
    settings.validate()
    return mp.light_table_options(settings)


def random_ap1() -> np.ndarray:
    rng = np.random.default_rng(20261127)
    colours = rng.uniform(-0.2, 1.0, (4096, 3)) * 2.0 ** rng.uniform(-6.0, 4.0, (4096, 1))
    # One row: the exposure step applies no image plane to an image below 16 pixels high.
    return colours.astype(np.float32).reshape(1, 4096, 3)


def study(stock: str) -> dict:
    started = time.perf_counter()
    options = product_options(stock)
    if options.scene_light != "D55":
        raise ValueError(f"{stock}: scene light 'reference' is {options.scene_light}, not D55")
    model = pf.ProductLayers(stock, options, pf.PRODUCT_STRENGTH)
    q = pf.check_inputs(model)
    reference = model.develop_strength(q, pf.PRODUCT_STRENGTH)[0]
    steps = {}
    for count in range(1, MAX_STUDY_STEPS + 1):
        values = pf.product_values(model, primary_steps=count) if pf.has_primary_donor(stock) else pf.product_values(model)
        values["steps"] = np.array(count, dtype=np.int64)
        steps[count] = float(np.abs(pf.develop_product(model, values, q) - reference).max())
        if not pf.has_primary_donor(stock):
            break
    # Band support: the same AP1 through the full and the cut bands (no image plane: 1 row).
    image = random_ap1()
    grey = np.full((1, 1, 3), 0.18, dtype=np.float32)
    full = FujiLayers(stock, options, pf.PRODUCT_STRENGTH)
    support = 0.0
    for colours in (grey, image):
        a = model.develop_strength(model.exposures(colours, LayerParameters())[0], pf.PRODUCT_STRENGTH)[0]
        b = full.develop_strength(full.exposures(colours, LayerParameters())[0], pf.PRODUCT_STRENGTH)[0]
        support = max(support, float(np.abs(a - b).max()))
    return {"active_records": int(3 + len(TOPOLOGIES[stock]["auxiliary_bands"])), "primary_donor": pf.has_primary_donor(stock),
            "largest_difference_by_steps": steps, "band_support_largest_difference": support,
            "band_support_within_limit": support <= BAND_SUPPORT_LIMIT, "seconds": round(time.perf_counter() - started, 2)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stock", choices=sorted(TOPOLOGIES))
    parser.add_argument("--support-sigma", type=float, default=pf.AUXILIARY_SUPPORT_SIGMA, help="rule auxiliary_band_support: the half width of each band in sigma")
    args = parser.parse_args()
    pf.AUXILIARY_SUPPORT_SIGMA = args.support_sigma
    stocks = [args.stock] if args.stock else sorted(TOPOLOGIES)
    rows = {stock: study(stock) for stock in stocks}
    primary = [rows[s]["largest_difference_by_steps"] for s in stocks if rows[s]["primary_donor"]]
    first = next((n for n in range(1, MAX_STUDY_STEPS + 1) if all(r[n] <= pf.STEP_LIMIT for r in primary)), None) if primary else None
    selected = first + pf.STEP_MARGIN if first is not None else None
    if primary and selected != pf.PRIMARY_STEPS:
        raise ValueError(f"the study selects {selected} steps, product_form.PRIMARY_STEPS is {pf.PRIMARY_STEPS}")
    for stock in stocks:
        row = rows[stock]
        n = selected if row["primary_donor"] else 1
        row["selected_steps"] = n
        row["selected_largest_difference"] = row["largest_difference_by_steps"].get(n) if n else None
        row["steps_within_limit"] = n is not None and row["selected_largest_difference"] <= pf.STEP_LIMIT
        # Neutral: the ramp part of check_inputs with the selected steps against strength 0.
        model = pf.ProductLayers(stock, product_options(stock), pf.PRODUCT_STRENGTH)
        ramp = pf.check_inputs(model)[10000:]
        values = pf.product_values(model, primary_steps=n or 1)
        off = model.develop_strength(ramp, 0.0)[0]
        neutral = float(np.abs(pf.develop_product(model, values, ramp) - off).max())
        row["neutral_largest_difference"] = neutral
        row["neutral_within_limit"] = neutral <= NEUTRAL_LIMIT
        print(stock, json.dumps({k: v for k, v in row.items() if k != "largest_difference_by_steps"}), flush=True)
    record = {"strength": pf.PRODUCT_STRENGTH, "auxiliary_support_sigma": pf.AUXILIARY_SUPPORT_SIGMA,
              "limits": {"steps": pf.STEP_LIMIT, "band_support": BAND_SUPPORT_LIMIT, "neutral": NEUTRAL_LIMIT},
              "first_primary_steps_within_limit": first, "step_margin": pf.STEP_MARGIN, "selected_primary_steps": selected, "stocks": rows,
              "all_within_limits": all(r["steps_within_limit"] and r["band_support_within_limit"] and r["neutral_within_limit"] for r in rows.values()),
              "machine": {"os": platform.platform(), "python": sys.version.split()[0], "processor": platform.processor()}}
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"selected primary steps: {selected}; all within limits: {record['all_within_limits']}")
    return 0 if record["all_within_limits"] else 1


if __name__ == "__main__":
    sys.exit(main())
