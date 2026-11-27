"""P20 float64 finite-reservoir fixed-point evaluator on the CPU.

Input: log exposures, own-stock uniform response curves and directed donor links.
Output: three removed-dye records, exposure shifts and convergence counts.
Independent NumPy reference comparisons are in run_study.py. No GPU is claimed.
"""

from __future__ import annotations

import numpy as np
from numba import njit, prange

MAX_ITERATIONS = 64
ITERATION_TOLERANCE = 1e-11


@njit(cache=True)
def interpolate(
    h: float, curve: np.ndarray, start: float, step: float, length: int
) -> float:
    """Linear interpolation with the existing published endpoint rule."""
    coordinate = (h - start) / step
    if coordinate <= 0:
        return curve[0]
    if coordinate >= length - 1:
        return curve[length - 1]
    index = int(coordinate)
    fraction = coordinate - index
    return curve[index] * (1 - fraction) + curve[index + 1] * fraction


@njit(parallel=True, cache=True)
def develop_records(
    h: np.ndarray,
    neutral_h: np.ndarray,
    curves: np.ndarray,
    starts: np.ndarray,
    step: float,
    lengths: np.ndarray,
    tops: np.ndarray,
    donors: np.ndarray,
    targets: np.ndarray,
    reservoir_curves: np.ndarray,
    shares: np.ndarray,
    strength: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Solve each pixel independently and return failure counts without repair."""
    count = len(h)
    output = np.empty((count, 3), dtype=np.float64)
    changes = np.empty((count, 3), dtype=np.float64)
    iteration_counts = np.empty(count, dtype=np.int32)
    for pixel in prange(count):
        state = np.empty(3)
        for k in range(3):
            state[k] = interpolate(h[pixel, k], curves[k], starts[k], step, lengths[k])
        expected = np.empty(len(donors))
        auxiliary = np.empty(len(donors))
        for edge in range(len(donors)):
            d, t, c = donors[edge], targets[edge], reservoir_curves[edge]
            value = h[pixel, t] + neutral_h[d] - neutral_h[t]
            expected[edge] = (
                interpolate(value, curves[c], starts[c], step, lengths[c]) / tops[c]
            )
            auxiliary[edge] = (
                interpolate(h[pixel, d], curves[c], starts[c], step, lengths[c])
                / tops[c]
                if d >= 3
                else 0.0
            )
        converged = False
        delta = np.zeros(3)
        for iteration in range(MAX_ITERATIONS):
            delta[:] = 0.0
            for edge in range(len(donors)):
                d, t, c = donors[edge], targets[edge], reservoir_curves[edge]
                fraction = state[d] / tops[c] if d < 3 else auxiliary[edge]
                delta[t] -= strength * shares[edge] * (fraction - expected[edge])
            change = 0.0
            for k in range(3):
                value = interpolate(
                    h[pixel, k] + delta[k], curves[k], starts[k], step, lengths[k]
                )
                change = max(change, abs(value - state[k]))
                state[k] = value
            if change <= ITERATION_TOLERANCE:
                converged = True
                iteration_counts[pixel] = iteration + 1
                break
        if not converged:
            iteration_counts[pixel] = -MAX_ITERATIONS
        output[pixel, :] = state
        changes[pixel, :] = delta
    return output, changes, iteration_counts
