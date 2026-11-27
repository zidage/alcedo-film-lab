"""P19 five-record Astia prototype with two non-image colour-correction layers.

Input: P18 Astia data, the P1/P2 scene spectral prior, and explicit inferred
parameters. Output: removed dye amounts and the existing P9 light-table image.
No default profile or viewer setting is changed. No coefficient is measured
Astia chemistry. The two auxiliary layers respond to spectra and form no dye.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[2]
sys.path.insert(0, str(ROOT / "scripts/poc/p9_reversal_light_table"))
import reversal_film as rf  # noqa: E402


@dataclass(frozen=True)
class LayerParameters:
    """Explicit inferred auxiliary response parameters; all strengths are log10 H."""

    green_to_cyan: float = 0.24
    red_to_magenta: float = 0.24
    red_to_yellow: float = 0.24
    green_peak_nm: float = 520.0
    green_sigma_nm: float = 22.0
    red_peak_nm: float = 665.0
    red_sigma_nm: float = 25.0

    def validate(self) -> None:
        """Reject negative or non-finite parameters instead of changing them."""
        values = np.array(list(self.__dict__.values()))
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("P19 parameters must be finite and non-negative")
        if min(self.green_sigma_nm, self.red_sigma_nm) <= 0:
            raise ValueError("P19 spectral band widths must be positive")


CANDIDATES = {
    "baseline": LayerParameters(0., 0., 0.),
    "green_only": LayerParameters(.24, 0., 0.),
    "red_only": LayerParameters(0., .24, .24),
    "both_low": LayerParameters(.12, .12, .12),
    "both_medium": LayerParameters(.24, .24, .24),
    "both_high": LayerParameters(.36, .36, .36),
}


class AstiaLayers:
    """Spectral auxiliary exposures and neutral-ramp-preserving layer development."""

    def __init__(self, base: rf.ReversalPreview | None = None) -> None:
        self.base = base if base is not None else rf.ReversalPreview(rf.reversal_options("fuji_astia_100f"))
        if any(self.base.options.inhibition_total):
            raise ValueError("Explicit layer development needs a base without the MTF-derived colour interaction")
        self.curves = self.base.negative_curves
        self.middle = self.base.film.options.midscale_log_h
        # Normalized removed dye is an inferred proxy for developed first-stage
        # silver. Auxiliary layer sensitometry is not published.
        self.tops = np.array([c.density.max() for c in self.curves])
        if (self.tops <= 0).any():
            raise ValueError("P19 needs positive removed-dye ranges")
        self._aux_tables: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
        self._neutral_exposures: dict[tuple, np.ndarray] = {}

    def auxiliary_weights(self, parameters: LayerParameters) -> np.ndarray:
        """Two inferred non-negative spectral bands on the full reference grid."""
        p = parameters
        p.validate()
        grid = self.base.film.grid
        wl = grid.fine_wavelengths
        bands = np.stack([np.exp(-.5 * ((wl - p.green_peak_nm) / p.green_sigma_nm) ** 2),
                          np.exp(-.5 * ((wl - p.red_peak_nm) / p.red_sigma_nm) ** 2)])
        weights = grid.weights(bands)
        # Normalize to the same 18% D55 scene as the published characteristic
        # ramp. This sets exposure units; it does not change any curve cast.
        response = weights @ (.18 * self.base.light("D55"))
        if (response <= 0).any():
            raise ValueError("P19 auxiliary bands have no D55 response")
        return weights / response[:, None]

    def _auxiliary_table(self, parameters: LayerParameters) -> tuple[np.ndarray, np.ndarray]:
        key = (parameters.green_peak_nm, parameters.green_sigma_nm,
               parameters.red_peak_nm, parameters.red_sigma_nm)
        if key not in self._aux_tables:
            weights = self.auxiliary_weights(parameters)
            shapes = self.base._final_reflectance_table()
            table = ((shapes * self.base.scene_spectrum[None, :]) @ weights.T)
            table = table.reshape(rf.fp.UV_NODES, rf.fp.UV_NODES, len(weights))
            self._aux_tables[key] = (table, weights)
        return self._aux_tables[key]

    def exposures(self, ap1: np.ndarray, parameters: LayerParameters) -> tuple[np.ndarray, dict]:
        """Read five exposures without a spectral image; added calculations use float64.

        Main exposures retain P18 layer spread. The auxiliary donors are local;
        no spatial diffusion length is inferred from the MTF for colour action.
        """
        image = np.asarray(ap1, dtype=np.float32)
        if not np.isfinite(image).all():
            raise FloatingPointError("P19 input contains non-finite AP1 values")
        shape = image.shape
        if image.ndim == 2:
            image = image[None]
        image = rf.fp.reference_gamut_compress(image)
        main, moved_main, nonpositive_main = self.base._image_layer_exposure(image)
        spatial = min(image.shape[:2]) >= 16
        if spatial:
            pixel = self.base._pixel_um(image)
            main = self.base._spread_layers(main, pixel)
            if any(self.base.options.halation):
                main = rf.fk.mix_exposure(main, rf.fk.gaussian_blur(
                    main, self.base.options.halation_um / pixel),
                    np.array(self.base.options.halation, dtype=np.float64))
        table, weights = self._auxiliary_table(parameters)
        auxiliary_count = len(weights)
        located, moved, not_positive = self.base._projection().apply(
            (image.reshape(-1, 3).astype(np.float64) + self.base.options.scene_flare)
            @ self.base.c.ap1_to_xyz.T)
        positive = ~not_positive
        uv = rf.sr.MeasuredPriorLocal.chromaticity_uv(located[positive])
        coordinates = np.stack([uv[:, 0] / rf.fp.UV_MAX[0], uv[:, 1] / rf.fp.UV_MAX[1]]) * (rf.fp.UV_NODES - 1)
        auxiliary = np.zeros((len(located), auxiliary_count), dtype=np.float64)
        for k in range(auxiliary_count):
            auxiliary[positive, k] = located[positive, 1] * map_coordinates(
                table[..., k], coordinates, order=1, mode="nearest")
        q = np.concatenate([main.reshape(*shape[:-1], 3), auxiliary.reshape(*shape[:-1], auxiliary_count)], axis=-1)
        if not np.isfinite(q).all() or (q < 0).any():
            raise FloatingPointError("P19 spectral exposure is non-finite or negative")
        return q, dict(main_moved=int(moved_main), main_nonpositive_luminance=int(nonpositive_main), auxiliary_moved=int(moved.sum()),
                       auxiliary_nonpositive_luminance=int(not_positive.sum()),
                       exposure_dtype=str(q.dtype), exposure_bytes=q.nbytes)

    def _log_exposure(self, q: np.ndarray, offset: np.ndarray | float) -> np.ndarray:
        """Zero light uses the published lower endpoint; positive light uses log10."""
        log_q = np.full_like(q, -300.)
        np.log10(q, out=log_q, where=q > 0)
        return log_q + offset

    def _fraction(self, log_h: np.ndarray, layer: int) -> np.ndarray:
        """Inferred silver reservoir fraction, with the existing endpoint rule."""
        curve = self.curves[layer]
        return np.interp(log_h, curve.log_h, curve.density) / self.tops[layer]

    def neutral_exposures(self, parameters: LayerParameters) -> np.ndarray:
        """Five exposures of the unchanged P9 18% grey, including its prior spectrum.

        These values compensate the neutral response already included in the
        published curves. They never force the output RGB channels to be equal.
        """
        key = (parameters.green_peak_nm, parameters.green_sigma_nm,
               parameters.red_peak_nm, parameters.red_sigma_nm)
        if key not in self._neutral_exposures:
            q, _ = self.exposures(np.full((1, 1, 3), .18, dtype=np.float32), parameters)
            self._neutral_exposures[key] = q[0, 0]
        return self._neutral_exposures[key]

    def develop(self, exposures: np.ndarray, parameters: LayerParameters,
                dtype: type = np.float64) -> tuple[np.ndarray, dict]:
        """Develop five exposures into three dye-removal records.

        Each auxiliary donor inhibits first-development dye removal. In warm
        colours, the green donor is below its neutral-ramp contribution and the
        red donor is above it: cyan falls and magenta/yellow rise. Subtract the
        donor response already present on each recipient's neutral ramp, so the
        published neutral curves are not counted twice. Strengths remain inferred.
        """
        parameters.validate()
        q = np.asarray(exposures, dtype=dtype)
        if q.shape[-1] != 5 or not np.isfinite(q).all() or (q < 0).any():
            raise ValueError("P19 needs five finite, non-negative exposures")
        main_h = self._log_exposure(q[..., :3], self.base.film.negative_criterion_log_h.astype(dtype))
        aux_h = self._log_exposure(q[..., 3:], dtype(self.middle))
        neutral = self.neutral_exposures(parameters)
        neutral_main_h = self._log_exposure(neutral[:3], self.base.film.negative_criterion_log_h)
        neutral_aux_h = self._log_exposure(neutral[3:], self.middle)
        green = self._fraction(aux_h[..., 0], 1)
        red = self._fraction(aux_h[..., 1], 0)
        expected_green_h = main_h[..., 0] + neutral_aux_h[0] - neutral_main_h[0]
        expected_red_g_h = main_h[..., 1] + neutral_aux_h[1] - neutral_main_h[1]
        expected_red_b_h = main_h[..., 2] + neutral_aux_h[1] - neutral_main_h[2]
        delta = np.stack([
            -parameters.green_to_cyan * (green - self._fraction(expected_green_h, 1)),
            -parameters.red_to_magenta * (red - self._fraction(expected_red_g_h, 0)),
            -parameters.red_to_yellow * (red - self._fraction(expected_red_b_h, 0)),
        ], axis=-1).astype(dtype)
        changed_h = main_h + delta
        record = np.stack([np.interp(changed_h[..., k], c.log_h, c.density)
                           for k, c in enumerate(self.curves)], axis=-1).astype(dtype)
        if not np.isfinite(record).all():
            raise FloatingPointError("P19 development produced a non-finite dye amount")
        low = sum(int((changed_h[..., k] < c.log_h[0]).sum()) for k, c in enumerate(self.curves))
        high = sum(int((changed_h[..., k] > c.log_h[-1]).sum()) for k, c in enumerate(self.curves))
        return record, dict(largest_log_h_change=np.max(np.abs(delta), axis=tuple(range(delta.ndim - 1))).tolist(),
                            below_published_endpoint=low, above_published_endpoint=high,
                            zero_exposures=int((q == 0).sum()))

    def display(self, record: np.ndarray) -> np.ndarray:
        """Use the unchanged P9 65^3 table, surround and display compression."""
        m = self.base
        shape = record.shape
        if record.ndim not in (2, 3) or record.shape[-1] != 3:
            raise ValueError("P19 display needs an N by 3 ramp or an image")
        image = record
        if record.ndim == 2:
            image = record[None]
        rgb = rf.fk.print_display(image.astype(np.float32), m._print_f32,
                                 m._grid_start, m._grid_step, m.xyz_to_display)
        if m.loupe_flare and min(image.shape[:2]) >= 16:
            # Same loupe operation as P9; P19 changes only the development record.
            blurred = rf.fk.gaussian_blur(rgb, m.loupe_flare_size * max(image.shape[:2]))
            rgb = (1 - m.loupe_flare) * rgb + m.loupe_flare * blurred
        rgb = m.surround(rgb)
        output = rf.fk.finish_display(rgb, bool(m.options.gamut_compress),
                                     np.array(m.options.gamut_threshold),
                                     np.array(m.options.gamut_limit), float(m.options.gamut_power))[0]
        return output.reshape(shape)


def write_json(path: Path, value: dict) -> None:
    """Write local or report evidence with LF line endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8", newline="\n")
