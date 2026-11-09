"""P17: optical dye separation and a shared spectral positive decoder.

Input: the developed negative record of P14, not display RGB.
Output: a positive emission spectrum integrated to XYZ and linear AP1.
The 481-node float64 decoder minimises relative entropy to D55 subject to
three shared sensor-response constraints. This is an inferred rendering
model, not a measured scanner or a recovery of the original scene spectrum.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/poc/p6_mvp_gui"))
import mvp_pipeline as mp
import negative_scan as ns

MOMENT_TOLERANCE = 2e-7
MAX_ITERATIONS = 48
MAX_LINE_SEARCH = 32
BATCH_SIZE = 1024
SENSOR_BOUNDARY_START = 0.8
SENSOR_BOUNDARY_INSET = 0.001


def isolated_optical_scale(model: ns.NegativeScanPreview) -> np.ndarray:
    """Unit dye amount to its own-band density: integral d_i W_i / integral W_i.

    This is a mean optical density, not -log of a band-integrated transmission.
    The same stated Gaussian bands are used for all stocks. The amount scale
    changes with a dye-basis normalisation; its optical density does not.
    """
    scan = model.read.scan
    dyes = model.negative.film.negative_dyes[:, scan.apd_nodes]
    scale = np.sum(dyes * scan.apd_weights, axis=1) / scan.apd_weights.sum(
        axis=1
    )
    if not np.isfinite(scale).all() or np.any(scale <= 0):
        raise ValueError(
            f"non-positive isolated optical-density scale {scale}"
        )
    return scale


def grey_amount(model: ns.NegativeScanPreview, value: float) -> np.ndarray:
    """Dye amounts of a neutral under this stock's balance light, float64."""
    n = model.negative
    q = n.layer_gain * n.c.layer_exposure(value * n.light(model.balance_light))
    record = n.negative_density(q[None])[0]
    return n.table_amounts(record)[0][0]


@dataclass
class OpticalMedium:
    """Common inversion slopes and common optical response functions of a medium."""

    gamma: np.ndarray
    decoder: "SpectralPositive"
    derivation: dict


def derive_medium(models: list[ns.NegativeScanPreview]) -> OpticalMedium:
    """Derive shared values from the declared medium pool, without colour targets."""
    scales = [isolated_optical_scale(m) for m in models]
    slopes = np.array(
        [
            (grey_amount(m, 0.36) - grey_amount(m, 0.09))
            * s
            / (2 * np.log10(2))
            for m, s in zip(models, scales)
        ]
    )
    if np.any(slopes <= 0):
        raise ValueError(f"non-positive pool optical-density slopes {slopes}")
    sensitivities = ns.average_sensitivities(
        [m.read for m in models], [m.balance_light for m in models]
    )
    decoder = SpectralPositive(models[0], sensitivities)
    return OpticalMedium(
        slopes.mean(axis=0),
        decoder,
        {
            "stock_slopes": slopes.tolist(),
            "gamma": slopes.mean(axis=0).tolist(),
            "isolated_optical_scales": [s.tolist() for s in scales],
        },
    )


class SpectralPositive:
    """One spectral decoder for every stock of a medium, with explicit sensor-domain compression."""

    def __init__(
        self, model: ns.NegativeScanPreview, response: np.ndarray
    ) -> None:
        n = model.negative
        self.response = response / response.sum(axis=1, keepdims=True)
        light = n.light("D55")
        prior = light / light.sum()
        # D55 has zero energy at the end of the full model grid. At those
        # nodes every weighted sensor response must also be zero; define the
        # unused basis value as zero without changing the wavelength grid.
        if np.any(self.response[:, prior == 0] != 0):
            raise ValueError(
                "nonzero sensor response where the D55 prior has zero energy"
            )
        basis = np.divide(
            self.response,
            prior[None],
            out=np.zeros_like(self.response),
            where=prior[None] > 0,
        )
        self.basis = basis / basis.max(axis=1, keepdims=True)
        self.prior = prior
        self.mass = self.basis @ prior
        self.jacobian_weights = (
            self.response[:, None, :] * self.basis[None, :, :]
        ).reshape(9, -1)
        self.xyz_weights = n.c.w_xyz * light[None]
        self.xyz_weights /= self.xyz_weights[1].sum()
        white = self.xyz_weights.sum(axis=1)
        self.xyz_to_ap1 = n.c.xyz_to_ap1 @ mp.fp.bradford_matrix(
            white, n.c.ap1_to_xyz @ np.ones(3)
        )
        total = self.response.sum(axis=0)
        support = total > 1e-14
        locus = (self.response[:, support] / total[support]).T[:, [0, 2]]
        self.faces = ConvexHull(locus).equations

    def project_response(
        self, target: np.ndarray
    ) -> tuple[np.ndarray, int, float]:
        """Smooth radial compression into the feasible sensor-response simplex.

        It starts at 80% of the ray to the spectral boundary and approaches a
        0.1% inset boundary. This changes requested layer ratios explicitly;
        counts and largest relative changes are returned for every render.
        """
        total = target.sum(axis=1, keepdims=True)
        chroma = target / total
        xy = chroma[:, [0, 2]]
        centre = np.array([1 / 3, 1 / 3])
        delta = xy - centre
        denominator = delta @ self.faces[:, :2].T
        room = -(self.faces[:, :2] @ centre + self.faces[:, 2])
        ratios = np.divide(
            denominator,
            room[None],
            out=np.zeros_like(denominator),
            where=denominator > 0,
        )
        radial = ratios.max(axis=1)
        start = SENSOR_BOUNDARY_START
        limit = 1 - SENSOR_BOUNDARY_INSET
        mapped = np.where(
            radial <= start,
            radial,
            start
            + (limit - start)
            * (-np.expm1(-(radial - start) / (limit - start))),
        )
        factor = np.divide(
            mapped, radial, out=np.ones_like(radial), where=radial > 0
        )
        xy = centre + delta * factor[:, None]
        projected = (
            np.stack([xy[:, 0], 1 - xy.sum(axis=1), xy[:, 1]], axis=1) * total
        )
        change = np.max(np.abs(projected - target) / np.maximum(target, 1e-30))
        return projected, int((radial > start).sum()), float(change)

    def solve(self, target: np.ndarray) -> tuple[np.ndarray, dict]:
        """Convex-dual Newton solve with Armijo line search; failure raises the real error."""
        theta = np.zeros_like(target)
        rhs = target * self.mass
        iterations = 0
        for iterations in range(MAX_ITERATIONS):
            spectrum = np.exp(theta @ self.basis)
            observed = spectrum @ self.response.T
            residual = observed - target
            error = np.max(np.abs(residual) / target, axis=1)
            active = error > MOMENT_TOLERANCE
            if not active.any():
                break
            r = spectrum[active]
            jacobian = (r @ self.jacobian_weights.T).reshape(-1, 3, 3)
            direction = np.linalg.solve(
                jacobian, -residual[active, ..., None]
            )[..., 0]
            old_theta = theta[active].copy()
            old_objective = r @ self.prior - np.sum(
                old_theta * rhs[active], axis=1
            )
            derivative = np.sum(
                residual[active] * self.mass * direction, axis=1
            )
            step = np.ones(len(direction))
            accepted = np.zeros(len(direction), dtype=bool)
            for _ in range(MAX_LINE_SEARCH):
                pending = ~accepted
                trial_theta = (
                    old_theta[pending]
                    + step[pending, None] * direction[pending]
                )
                exponent = trial_theta @ self.basis
                valid = np.max(exponent, axis=1) < 600
                objective = np.full(len(trial_theta), np.inf)
                objective[valid] = np.exp(
                    exponent[valid]
                ) @ self.prior - np.sum(
                    trial_theta[valid] * rhs[active][pending][valid], axis=1
                )
                good = (
                    objective
                    <= old_objective[pending]
                    + 1e-4 * step[pending] * derivative[pending]
                    + 1e-14
                )
                selected = np.flatnonzero(pending)[good]
                accepted[selected] = True
                if accepted.all():
                    break
                step[~accepted] *= 0.5
            if not accepted.all():
                raise RuntimeError(
                    f"spectral moment line search failed for {int((~accepted).sum())} samples"
                )
            theta[active] = old_theta + step[:, None] * direction
        spectrum = np.exp(theta @ self.basis)
        error = float(
            np.max(np.abs(spectrum @ self.response.T - target) / target)
        )
        if not np.isfinite(spectrum).all() or error > MOMENT_TOLERANCE:
            raise RuntimeError(
                f"spectral moment solve error {error}, limit {MOMENT_TOLERANCE}, iterations {iterations+1}"
            )
        return spectrum, {
            "moment_relative_error": error,
            "iterations": iterations + 1,
        }

    def decode(
        self, positive: np.ndarray, batch_size: int = BATCH_SIZE
    ) -> tuple[np.ndarray, dict]:
        """Positive layer-response values to AP1 by 481-node spectral integration."""
        shape = positive.shape
        flat = np.asarray(positive, dtype=np.float64).reshape(-1, 3)
        if not np.isfinite(flat).all() or (flat < 0).any():
            raise ValueError(
                "spectral decoder needs finite non-negative layer response"
            )
        ap1 = np.zeros_like(flat)
        stats = {
            "moment_relative_error": 0.0,
            "max_iterations": 0,
            "sensor_domain_compressed": 0,
            "largest_relative_response_change": 0.0,
            "pixels": len(flat),
            "minimum_spectral_shape": 1.0,
        }
        for first in range(0, len(flat), batch_size):
            last = min(first + batch_size, len(flat))
            block = flat[first:last]
            level = block.mean(axis=1)
            nonblack = level > 0
            if not nonblack.any():
                continue
            target = block[nonblack] / level[nonblack, None]
            target, count, change = self.project_response(target)
            spectrum, info = self.solve(target)
            stats["minimum_spectral_shape"] = min(
                stats["minimum_spectral_shape"], float(spectrum.min())
            )
            xyz = (spectrum @ self.xyz_weights.T) * level[nonblack, None]
            ap1[first:last][nonblack] = xyz @ self.xyz_to_ap1.T
            stats["moment_relative_error"] = max(
                stats["moment_relative_error"], info["moment_relative_error"]
            )
            stats["max_iterations"] = max(
                stats["max_iterations"], info["iterations"]
            )
            stats["sensor_domain_compressed"] += count
            stats["largest_relative_response_change"] = max(
                stats["largest_relative_response_change"], change
            )
        stats["ap1_below_zero"] = int((ap1 < 0).any(axis=1).sum())
        return ap1.reshape(shape), stats


class OpticalScan:
    """The same optical rule for every stock; per-stock inputs are its material model and grey aim."""

    def __init__(
        self, model: ns.NegativeScanPreview, medium: OpticalMedium
    ) -> None:
        self.model = model
        self.medium = medium
        self.scale = isolated_optical_scale(model)
        self.aim = grey_amount(model, 0.18) * self.scale
        self.base_positive = 0.18 * 10 ** (-self.aim / medium.gamma)

    def positive_from_amounts(self, amounts: np.ndarray) -> np.ndarray:
        """Common-medium straight-line inversion in separated optical density coordinates."""
        positive = 0.18 * 10 ** (
            (amounts * self.scale - self.aim) / self.medium.gamma
        )
        result = (
            0.18
            * (positive - self.base_positive)
            / (0.18 - self.base_positive)
        )
        if (result < -1e-12).any() or not np.isfinite(result).all():
            raise ValueError(
                "optical inversion produced negative or non-finite values"
            )
        return np.maximum(result, 0.0)

    def render_record(self, record: np.ndarray) -> tuple[np.ndarray, dict]:
        amounts, not_reached = self.model.negative.table_amounts(record)
        if not_reached:
            raise RuntimeError(
                f"optical dye solve did not reach for {not_reached} samples"
            )
        positive = self.positive_from_amounts(amounts)
        ap1, info = self.medium.decoder.decode(positive)
        code = ns.dt.render_native("opendrt", ap1, mp.fp.srgb_encode)
        if not np.isfinite(code).all():
            raise FloatingPointError("non-finite optical scan display")
        return code, info
