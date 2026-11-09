"""P17: demonstrate the non-uniqueness of dyes inferred from Ektar's neutral spectrum.

Input: the published-domain midscale neutral and D-min curves of the current profile.
Output: results/p17_optical_scan/dye_ambiguity.json. No profile is changed.
This constructs two non-negative dye sets with exactly the same midscale sum;
it does not claim that both reproduce every characteristic-curve measurement.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/poc/p0_data_and_reference"))
from film_spectral_reference import band_split_dyes


def main() -> None:
    profile = json.loads(
        (ROOT / "profiles/kodak_ektar_100.json").read_text(encoding="utf-8")
    )
    curves = profile["charts"]["spectral_dye_density"]["curves"]
    neutral, base = curves["midscale_neutral"], curves["minimum_density"]
    low = max(neutral["x"][0], base["x"][0])
    high = min(neutral["x"][-1], base["x"][-1])
    wavelengths = np.arange(low, high + 1.0, 1.0)
    base_density = np.interp(wavelengths, base["x"], base["y"])
    total = np.interp(wavelengths, neutral["x"], neutral["y"]) - base_density
    if (total < 0).any():
        raise ValueError("published neutral density is below D-min")
    dyes, rule = band_split_dyes(wavelengths, total)
    alternative = dyes.copy()
    transfer = 0.4 * np.divide(
        dyes[0] * dyes[1],
        dyes[0] + dyes[1],
        out=np.zeros_like(total),
        where=(dyes[0] + dyes[1]) > 0,
    )
    alternative[0] += transfer
    alternative[1] -= transfer
    closure = float(np.max(np.abs(dyes.sum(axis=0) - alternative.sum(axis=0))))
    assert closure <= 1e-12 and alternative.min() >= 0
    measurements = []
    for amounts in ([1.0, 1.0, 1.0], [1.5, 0.5, 1.0], [0.5, 1.5, 1.0]):
        density = base_density + np.asarray(amounts) @ dyes
        changed = base_density + np.asarray(amounts) @ alternative
        measurements.append(
            {
                "amounts": amounts,
                "max_spectral_density_difference": float(
                    np.max(np.abs(changed - density))
                ),
                "max_transmittance_difference": float(
                    np.max(np.abs(10 ** (-changed) - 10 ** (-density)))
                ),
            }
        )
    result = {
        "stock": "kodak_ektar_100",
        "wavelength_start_nm": low,
        "wavelength_end_nm": high,
        "step_nm": 1.0,
        "extrapolation": "none; common published domain only",
        "perturbation": "transfer 0.4*C*M/(C+M) from magenta to cyan; yellow unchanged",
        "provenance": "calculated ambiguity example, not new material data",
        "neutral_sum_max_error": closure,
        "minimum_alternative_dye_density": float(alternative.min()),
        "measurements": measurements,
        "existing_band_split_rule": rule,
        "limit": "Only the midscale spectral sum is held. This does not show that the alternatives reproduce all Status M curves.",
    }
    out = ROOT / "results/p17_optical_scan/dye_ambiguity.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
