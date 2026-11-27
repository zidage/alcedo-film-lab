"""P20 product form: the layer development of the Alcedo Studio kernels (CUDA, Metal and OpenCL).

Input: a P20 material (stock_layers.json) and the P9/P18 reversal model of the stock.
Output: the values that build_product_resources.py stores in resource schema 12, a float32
point evaluator of the product kernels, and its comparison with the converged float64
P20 evaluator. Step: P20, section 9 of the report; Alcedo Studio issue of the port.

Rules of the product form, in addition to the P20 model:
- 'product_layer_strength': one fixed coefficient, PRODUCT_STRENGTH (0.24, the medium review
  value that the P6 viewer starts at). The product has no strength control.
- 'auxiliary_band_support': each inferred auxiliary band is zero outside its centre +- 5 sigma,
  on the 0.1 nm fine grid, and is then normalized to the 18 % D55 grey as in P20. The support
  keeps the compact reflectance table finite in wavelength: the Astia red band has 5.3 % of its
  mass above 705 nm, the end of the schema 11 table, and an unbounded Gaussian has no end. The
  step study measured 4 sigma first; it failed the declared band support limit on Astia.
- 'd55_neutral_reference': the neutral log H of each record comes from the 18 % grey under D55,
  for every scene light (P20 section 8). It is one set of values per stock.
- 'fixed_development_steps': the kernels start at the undeveloped record s_i(h_i) and apply the
  map of P20 section 4 a fixed count of times, with no convergence test. A stock with no
  primary-donor link has a constant delta, so one step is exact. A stock with primary donors
  takes PRIMARY_STEPS: the smallest count whose largest difference from the converged float64
  evaluator is within STEP_LIMIT on the inputs of step_study.py, plus STEP_MARGIN steps. Each
  step reduces the difference about ten times, so the margin covers inputs outside the study.
- 'float32_kernel': exposures, logarithms, curve reads and sums are float32, as in the kernels.
  The record curves and the offsets are the stored float64 values rounded to float32.

Log exposure of a record: h = offset + log10(max(q, 1e-30)), offset = the criterion log H of
the record for an image record and the midscale log H of the stock for an auxiliary record.
The P20 evaluator writes -300 + offset for q = 0; both values are below every curve domain, so
the endpoint rule gives the same reads. A link (donor d, target t, curve c, coefficient
k = strength * share) adds -k (actual - expected) to delta_t, with
expected = s_c(h_t + n_d - n_t) / top_c, n the neutral log H, top_c = dye_max_c, and actual =
s_d / top_c for an image donor (the current state) or s_c(h_d) / top_c for an auxiliary donor.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from fuji_layers import FujiLayers, TOPOLOGIES, rf  # noqa: E402
from astia_layers import LayerParameters  # noqa: E402

PRODUCT_STRENGTH = 0.24
AUXILIARY_SUPPORT_SIGMA = 5.0
# Largest removed-dye difference of the product form from the converged float64 evaluator.
# It is the float32 limit of P20 section 5, declared before the step study.
STEP_LIMIT = 2e-5
STEP_MARGIN = 2
# From step_study.py (P20 report section 9): 4 steps are the first within STEP_LIMIT for
# Velvia 50 and Provia 100F at PRODUCT_STRENGTH, plus STEP_MARGIN.
PRIMARY_STEPS = 6
LOG_FLOOR = np.float32(1e-30)


class ProductLayers(FujiLayers):
    """The P20 model with rule 'auxiliary_band_support' and the D55 neutral of the product."""

    def auxiliary_weights(self, parameters: LayerParameters) -> np.ndarray:
        grid = self.base.film.grid
        bands = self.topology["auxiliary_bands"]
        if not bands:
            return np.empty((0, len(grid.wavelengths)), dtype=np.float64)
        fine = grid.fine_wavelengths
        curves = np.stack([
            np.where(np.abs(fine - b["centre_nm"]) <= AUXILIARY_SUPPORT_SIGMA * b["sigma_nm"],
                     np.exp(-0.5 * ((fine - b["centre_nm"]) / b["sigma_nm"]) ** 2), 0.0)
            for b in bands])
        weights = grid.weights(curves)
        normalization = weights @ (0.18 * self.base.light("D55"))
        if not np.isfinite(weights).all() or (normalization <= 0).any():
            raise ValueError(f"{self.stock}: invalid auxiliary spectral band")
        return weights / normalization[:, None]

    def neutral_exposures(self, parameters: LayerParameters) -> np.ndarray:
        if self.base.options.scene_light == "D55":
            return super(FujiLayers, self).neutral_exposures(parameters)
        if not hasattr(self, "_d55_neutral"):
            reference = ProductLayers(self.stock, replace(self.source_options, scene_light="D55"), self.strength)
            self._d55_neutral = reference.neutral_exposures(parameters).copy()
        return self._d55_neutral

    def record_offsets(self) -> np.ndarray:
        count = 3 + len(self.topology["auxiliary_bands"])
        return np.r_[self.base.film.negative_criterion_log_h, np.full(count - 3, self.middle)].astype(np.float64)

    def neutral_log_h(self) -> np.ndarray:
        """Rule 'd55_neutral_reference': h of each record for the 18 % D55 grey."""
        return self._log_exposure(self.neutral_exposures(LayerParameters()), self.record_offsets())


def has_primary_donor(stock: str) -> bool:
    return any(link["donor"] < 3 for link in TOPOLOGIES[stock]["links"])


def development_steps(stock: str, primary_steps: int = PRIMARY_STEPS) -> int:
    """Rule 'fixed_development_steps'."""
    if not has_primary_donor(stock):
        return 1
    if primary_steps < 1:
        raise ValueError("PRIMARY_STEPS is not selected: run step_study.py")
    return primary_steps


def product_values(model: ProductLayers, strength: float = PRODUCT_STRENGTH, primary_steps: int = PRIMARY_STEPS) -> dict[str, np.ndarray]:
    """The arrays of group 'reversal/<film>/layers/' of resource schema 12.

    'auxiliary_exposure_weights' has the units of 'exposure_weights' divided by the camera
    layer gain: Q_aux = radiance @ weights.T, with no layer gain (P19 section 4).
    """
    # The kernels divide by dye_max: the largest removed dye of each curve is dye_max.
    if not np.allclose(model.tops, model.base.dye_max, rtol=1e-12, atol=0.0):
        raise ValueError(f"{model.stock}: the reservoir top differs from dye_max by {np.abs(model.tops - model.base.dye_max).max():.3g}")
    links = model.topology["links"]
    weights = model.auxiliary_weights(LayerParameters())
    values = {
        "record_count": np.array(3 + len(weights), dtype=np.int64),
        "record_log_h_offset": model.record_offsets(),
        "neutral_log_h": np.asarray(model.neutral_log_h(), dtype=np.float64),
        "link_donor": np.array([link["donor"] for link in links], dtype=np.int64),
        "link_target": np.array([link["target"] for link in links], dtype=np.int64),
        "link_curve": np.array([link["reservoir_curve"] for link in links], dtype=np.int64),
        "link_coefficient": np.array([strength * link["share"] for link in links], dtype=np.float64),
        "strength": np.array(float(strength), dtype=np.float64),
        "steps": np.array(development_steps(model.stock, primary_steps), dtype=np.int64),
    }
    # A stock with three image records only has no auxiliary weights.
    if len(weights):
        values["auxiliary_exposure_weights"] = np.asarray(weights, dtype=np.float64)
    return values


def _read(curves: np.ndarray, starts: np.ndarray, step: np.float32, lengths: np.ndarray, layer: np.ndarray | int, h: np.ndarray) -> np.ndarray:
    """FilmKernelReadCurve in float32: linear between nodes, the end value outside."""
    layer = np.broadcast_to(np.asarray(layer), h.shape)
    t = (h - starts[layer]) / step
    last = (lengths[layer] - 1).astype(np.float32)
    index = np.clip(np.floor(t), 0, last - 1).astype(np.int64)
    share = (t - index.astype(np.float32)).astype(np.float32)
    low, high = curves[layer, index], curves[layer, index + 1]
    value = (low + share * (high - low)).astype(np.float32)
    value = np.where(t > 0, value, curves[layer, 0])
    return np.where(t >= last, curves[layer, lengths[layer] - 1], value).astype(np.float32)


def develop_product(model: ProductLayers, values: dict[str, np.ndarray], exposures: np.ndarray) -> np.ndarray:
    """The float32 point evaluator of the product kernels: exposures (..., records) to the record (..., 3)."""
    count = int(values["record_count"])
    q = np.asarray(exposures, dtype=np.float32)
    if q.shape[-1] != count or not np.isfinite(q).all() or (q < 0).any():
        raise ValueError(f"{model.stock}: expected {count} finite non-negative exposures")
    shape = q.shape[:-1]
    q = q.reshape(-1, count)
    stored = model.base._curves_f64.astype(np.float32)
    starts = np.asarray(model.base._curve_start, dtype=np.float32)
    step = np.float32(model.base._curve_step)
    lengths = np.asarray(model.base._curve_lengths, dtype=np.int64)
    tops = np.asarray(model.base.dye_max, dtype=np.float32)
    offsets = values["record_log_h_offset"].astype(np.float32)
    neutral = values["neutral_log_h"].astype(np.float32)
    h = (offsets[None, :] + np.log10(np.maximum(q, LOG_FLOOR))).astype(np.float32)
    links = list(zip(values["link_donor"], values["link_target"], values["link_curve"], values["link_coefficient"].astype(np.float32)))
    expected = [_read(stored, starts, step, lengths, c, h[:, t] + (neutral[d] - neutral[t])) / tops[c] for d, t, c, _ in links]
    auxiliary = [_read(stored, starts, step, lengths, c, h[:, d]) / tops[c] if d >= 3 else None for d, t, c, _ in links]
    state = np.stack([_read(stored, starts, step, lengths, k, h[:, k]) for k in range(3)], axis=1)
    for _ in range(int(values["steps"])):
        delta = np.zeros((len(q), 3), dtype=np.float32)
        for (d, t, c, k), e, a in zip(links, expected, auxiliary):
            actual = state[:, d] / tops[c] if d < 3 else a
            delta[:, t] -= k * (actual - e)
        state = np.stack([_read(stored, starts, step, lengths, k, h[:, k] + delta[:, k]) for k in range(3)], axis=1)
    if not np.isfinite(state).all():
        raise FloatingPointError(f"{model.stock}: the product form gave a value that is not finite")
    return state.reshape(*shape, 3)


def check_inputs(model: ProductLayers) -> np.ndarray:
    """The exposures of the step study: the P20 random set (seed 20, +-8 decades) and the neutral ramp."""
    neutral = model.neutral_exposures(LayerParameters())
    rng = np.random.default_rng(20)
    random = neutral * 10.0 ** rng.uniform(-8, 8, (10000, len(neutral)))
    ramp = neutral * (2.0 ** np.linspace(-12, 12, 1001))[:, None]
    return np.concatenate([random, ramp])
