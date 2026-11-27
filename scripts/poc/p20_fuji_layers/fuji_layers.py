"""P20 finite-reservoir development for the four existing Fuji reversal stocks.

Input: each stock's own P9/P18 curves, dyes and explicit layer topology.
Output: three removed-dye records and the P9 light-table image. Colour action
is separate from the MTF. Band shapes, links and strengths are marked as
inferred; no stock is represented by the curves of another stock.
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[2]
sys.path.insert(0, str(ROOT / "scripts/poc/p19_astia_layers"))
from astia_layers import AstiaLayers, LayerParameters, rf  # noqa: E402

sys.path.insert(0, str(SCRIPT_DIR))
from development_kernel import develop_records, ITERATION_TOLERANCE, MAX_ITERATIONS  # noqa: E402

TOPOLOGIES = json.loads((SCRIPT_DIR / "stock_layers.json").read_text(encoding="utf-8"))
STRENGTHS = {"off": 0.0, "low": 0.12, "medium": 0.24, "high": 0.36}


class FujiLayers(AstiaLayers):
    """Own-stock nonlinear donor-to-recipient development, with optional CEL/MCCL."""

    def __init__(
        self,
        stock: str,
        options: rf.fp.FilmOptions | None = None,
        strength: float = 0.24,
    ) -> None:
        if stock not in TOPOLOGIES:
            raise ValueError(f"No P20 layer topology for {stock}")
        self.stock = stock
        self.topology = TOPOLOGIES[stock]
        options = options if options is not None else rf.reversal_options(stock)
        if options.negative_profile != stock:
            raise ValueError("Fuji layer options must name the selected stock")
        if not np.isfinite(strength) or strength < 0:
            raise ValueError("Fuji layer strength must be finite and non-negative")
        self.strength = strength
        self.source_options = options
        # The new model replaces the old MTF-derived colour term in this
        # explicit P20 path. Keep the stock's measured/fitted optical spread.
        options = replace(
            options, inhibition_total=(0.0, 0.0, 0.0), inhibition_image=(0.0, 0.0, 0.0)
        )
        super().__init__(rf.ReversalPreview(options))

    @property
    def c(self) -> rf.sr.Colorimetry:
        """Colour calculations used by the shared RAW decoder."""
        return self.base.c

    def neutral_exposures(self, parameters: LayerParameters) -> np.ndarray:
        """Keep D55 as the neutral calibration when the scene light changes.

        A non-D55 scene must not redefine the neutral compensation of the film.
        The reference has the same optical controls and spectral prior. Only its
        illuminant is D55. No scene-colour balance is applied to the image.
        """
        if self.base.options.scene_light == "D55":
            return super().neutral_exposures(parameters)
        if not hasattr(self, "_d55_neutral"):
            reference = FujiLayers(
                self.stock,
                replace(self.source_options, scene_light="D55"),
                self.strength,
            )
            self._d55_neutral = reference.neutral_exposures(parameters).copy()
        return self._d55_neutral

    def auxiliary_weights(self, parameters: LayerParameters) -> np.ndarray:
        """Actual configured auxiliary count: zero for the three-record stocks."""
        grid = self.base.film.grid
        bands = self.topology["auxiliary_bands"]
        if not bands:
            return np.empty((0, len(grid.wavelengths)), dtype=np.float64)
        fine = grid.fine_wavelengths
        curves = np.stack(
            [
                np.exp(-0.5 * ((fine - b["centre_nm"]) / b["sigma_nm"]) ** 2)
                for b in bands
            ]
        )
        weights = grid.weights(curves)
        normalization = weights @ (0.18 * self.base.light("D55"))
        if not np.isfinite(weights).all() or (normalization <= 0).any():
            raise ValueError(f"{self.stock}: invalid auxiliary spectral band")
        return weights / normalization[:, None]

    def develop_strength(
        self, exposures: np.ndarray, strength: float, dtype: type = np.float64
    ) -> tuple[np.ndarray, dict]:
        """Apply nonlinear first-development inhibition while retaining neutral curves.

        Every link reads a donor reservoir fraction from this stock's own curve.
        Its recipient counterpart on the existing neutral ray is subtracted to
        avoid counting that neutral response twice. There is no RGB correction
        matrix or adjustment fitted to a colour chart.
        """
        if not np.isfinite(strength) or strength < 0:
            raise ValueError("P20 strength must be finite and non-negative")
        q = np.asarray(exposures, dtype=dtype)
        count = 3 + len(self.topology["auxiliary_bands"])
        if q.shape[-1] != count or not np.isfinite(q).all() or (q < 0).any():
            raise ValueError(
                f"{self.stock}: expected {count} finite non-negative exposures"
            )
        offsets = np.r_[
            self.base.film.negative_criterion_log_h, np.full(count - 3, self.middle)
        ].astype(dtype)
        h = self._log_exposure(q, offsets)
        neutral = self.neutral_exposures(LayerParameters())
        neutral_h = self._log_exposure(neutral, offsets)
        links = self.topology["links"]
        record, delta, iterations = develop_records(
            np.ascontiguousarray(h.reshape(-1, count), dtype=np.float64),
            neutral_h.astype(np.float64),
            self.base._curves_f64,
            self.base._curve_start,
            self.base._curve_step,
            self.base._curve_lengths,
            self.tops,
            *[
                np.array([link[key] for link in links], dtype=np.int64)
                for key in ("donor", "target", "reservoir_curve")
            ],
            np.array([link["share"] for link in links]),
            strength,
        )
        if (iterations < 0).any():
            raise ArithmeticError(
                f"{self.stock}: {int((iterations < 0).sum())} pixels did not converge "
                f"within {MAX_ITERATIONS} iterations at {ITERATION_TOLERANCE}"
            )
        record = record.reshape(*q.shape[:-1], 3).astype(dtype)
        delta = delta.reshape(*q.shape[:-1], 3)
        changed = h[..., :3] + delta
        if not np.isfinite(record).all():
            raise FloatingPointError(f"{self.stock}: non-finite developed dye")
        return record, dict(
            active_records=count,
            largest_iteration_count=int(iterations.max()),
            largest_log_h_change=np.max(
                np.abs(delta), axis=tuple(range(delta.ndim - 1))
            ).tolist(),
            below_endpoint=sum(
                int((changed[..., k] < c.log_h[0]).sum())
                for k, c in enumerate(self.curves)
            ),
            above_endpoint=sum(
                int((changed[..., k] > c.log_h[-1]).sum())
                for k, c in enumerate(self.curves)
            ),
            zero_exposures=int((q == 0).sum()),
        )

    def reference_develop(self, exposures: np.ndarray, strength: float) -> np.ndarray:
        """Independent float64 NumPy interpolation and reciprocal donor iteration."""
        q = np.asarray(exposures, dtype=np.float64)
        count = 3 + len(self.topology["auxiliary_bands"])
        offsets = np.r_[
            self.base.film.negative_criterion_log_h, np.full(count - 3, self.middle)
        ]
        h = self._log_exposure(q, offsets)
        nh = self._log_exposure(self.neutral_exposures(LayerParameters()), offsets)
        state = np.stack(
            [
                np.interp(h[..., k], c.log_h, c.density)
                for k, c in enumerate(self.curves)
            ],
            axis=-1,
        )
        for _ in range(MAX_ITERATIONS):
            delta = np.zeros_like(state)
            for link in self.topology["links"]:
                d, t, c = link["donor"], link["target"], link["reservoir_curve"]
                actual = (
                    state[..., d] / self.tops[c]
                    if d < 3
                    else self._fraction(h[..., d], c)
                )
                expected = self._fraction(h[..., t] + nh[d] - nh[t], c)
                delta[..., t] -= strength * link["share"] * (actual - expected)
            next_state = np.stack(
                [
                    np.interp(h[..., k] + delta[..., k], c.log_h, c.density)
                    for k, c in enumerate(self.curves)
                ],
                axis=-1,
            )
            if np.max(np.abs(next_state - state)) <= ITERATION_TOLERANCE:
                return next_state
            state = next_state
        raise ArithmeticError(f"{self.stock}: NumPy reference did not converge")

    def render(
        self, image: np.ndarray, strength: float | None = None
    ) -> tuple[np.ndarray, dict]:
        """Render linear AP1 through the explicit P20 path at the chosen strength."""
        q, exposure = self.exposures(image, LayerParameters())
        coefficient = self.strength if strength is None else strength
        record, development = self.develop_strength(q, coefficient)
        output = self.display(record)
        if not np.isfinite(output).all() or ((output < 0) | (output > 1)).any():
            raise FloatingPointError(f"{self.stock}: invalid display output")
        return output, dict(exposure=exposure, development=development)
