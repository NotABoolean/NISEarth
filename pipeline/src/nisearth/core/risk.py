"""Pure INFORM-style risk index, classification, and Monte Carlo sensitivity analysis."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

CLASS_EDGES = (0.20, 0.35, 0.50, 0.65)
CLASS_NAMES = ("very_low", "low", "medium", "high", "very_high")


def combine_weighted(
    parts: dict[str, NDArray[np.floating]], weights: dict[str, float]
) -> NDArray[np.float64]:
    """Compute weighted arithmetic mean across factor arrays."""
    total_w = sum(weights.values())
    if total_w <= 0:
        raise ValueError("weights sum must be positive")
    acc = sum((parts[k] * w for k, w in weights.items()), start=0.0)
    return np.asarray(acc / total_w, dtype=np.float64)


def geometric_risk(
    hazard: NDArray[np.floating],
    exposure: NDArray[np.floating],
    vulnerability: NDArray[np.floating],
) -> NDArray[np.float64]:
    """Compute INFORM geometric mean ``(H * E * V) ** (1/3)`` bounded to ``[0, 1]``."""
    h = np.clip(hazard, 0.0, 1.0)
    e = np.clip(exposure, 0.0, 1.0)
    v = np.clip(vulnerability, 0.0, 1.0)
    return np.cbrt(h * e * v)


def classify_risk(risk: NDArray[np.floating], edges: Sequence[float] = CLASS_EDGES) -> NDArray[np.intp]:
    """Map continuous [0, 1] risk values into discrete class indices 0..len(edges)."""
    return np.digitize(risk, list(edges))


def compute_hazard(
    f_both: NDArray[np.floating],
    f_ref: NDArray[np.floating],
    f_radar: NDArray[np.floating],
    edge: NDArray[np.floating],
    intensity: NDArray[np.floating],
    w_ref: float,
    w_radar: float,
    w_edge: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Fuse radar and reference footprints with edge distance decay and intensity."""
    direct = np.clip((f_both + w_ref * f_ref + w_radar * f_radar) * intensity, 0.0, 1.0)
    return np.maximum(direct, w_edge * edge), direct


def monte_carlo_stability(
    *,
    f_both: NDArray[np.floating],
    f_ref: NDArray[np.floating],
    f_radar: NDArray[np.floating],
    edge: NDArray[np.floating],
    intensity: NDArray[np.floating],
    e_parts: dict[str, NDArray[np.floating]],
    v_parts: dict[str, NDArray[np.floating]],
    hz_weights: dict[str, float],
    exposure_weights: dict[str, float],
    vulnerability_weights: dict[str, float],
    pop: NDArray[np.floating],
    keep: NDArray[np.bool_],
    baseline_cls: NDArray[np.intp],
    runs: int = 300,
    spread: float = 0.25,
    seed: int = 42,
) -> tuple[NDArray[np.float64], list[float]]:
    """Perturb weights by +/- ``spread`` and return per-cell stability and high-risk pop."""
    rng = np.random.default_rng(seed)
    same = np.zeros(baseline_cls.shape, dtype=np.float64)
    pop_high: list[float] = []

    def jitter(w: dict[str, float]) -> dict[str, float]:
        return {k: v * float(rng.uniform(1.0 - spread, 1.0 + spread)) for k, v in w.items()}

    for _ in range(runs):
        jh = jitter({k: hz_weights[k] for k in ("w_ref_only", "w_radar_only", "w_edge")})
        h, _ = compute_hazard(
            f_both,
            f_ref,
            f_radar,
            edge,
            intensity,
            min(1.0, jh["w_ref_only"]),
            min(1.0, jh["w_radar_only"]),
            jh["w_edge"],
        )
        r = geometric_risk(
            h,
            combine_weighted(e_parts, jitter(exposure_weights)),
            combine_weighted(v_parts, jitter(vulnerability_weights)),
        )
        c = classify_risk(r)
        same += c == baseline_cls
        pop_high.append(float(pop[keep & (c >= 3)].sum()))
    return same / runs, pop_high
