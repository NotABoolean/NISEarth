"""Pure InSAR phase conversion, orbital/topographic detrending, and time-series chaining."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

WAVELENGTH_M = 299_792_458.0 / 1.2575e9  # NISAR L-SAR frequency A (~23.8 cm)
PHASE_TO_CM = WAVELENGTH_M / (4.0 * np.pi) * 100.0  # rad -> cm along line of sight


def correct_interferogram(
    unw: NDArray[np.floating],
    coh: NDArray[np.floating],
    cc: NDArray[np.floating],
    iono: NDArray[np.floating] | None,
    dem: NDArray[np.floating],
    x_km: NDArray[np.floating],
    y_km: NDArray[np.floating],
    excl: NDArray[np.bool_],
    detrend: str = "ramp",
) -> tuple[NDArray[np.float32], NDArray[np.bool_]]:
    """Convert unwrapped phase (rad) to LOS displacement (cm) removing ramp and DEM-correlated delay.

    Positive displacement means ground moves toward the satellite (uplift); negative means away.
    """
    ph = unw - (np.nan_to_num(iono, nan=0.0) if iono is not None else 0.0)
    good = np.isfinite(ph) & (coh >= 0.3) & (cc > 0)
    if good.any():
        ids, counts = np.unique(cc[good], return_counts=True)
        good &= cc == ids[int(np.argmax(counts))]
    d = np.where(good, -ph * PHASE_TO_CM, np.nan)
    fit = good & ~excl & np.isfinite(dem)
    if detrend == "offset":
        ref = fit if int(fit.sum()) > 200 else good
        if ref.any():
            d = d - np.nanmedian(d[ref])
    elif int(fit.sum()) > 200:
        if detrend == "x_dem":
            design = np.column_stack([np.ones(int(fit.sum())), x_km[fit], dem[fit] / 1000.0])
            coef, *_ = np.linalg.lstsq(design, d[fit], rcond=None)
            model = coef[0] + coef[1] * x_km + coef[2] * np.nan_to_num(dem) / 1000.0
        else:
            design = np.column_stack([np.ones(int(fit.sum())), x_km[fit], y_km[fit], dem[fit] / 1000.0])
            coef, *_ = np.linalg.lstsq(design, d[fit], rcond=None)
            model = coef[0] + coef[1] * x_km + coef[2] * y_km + coef[3] * np.nan_to_num(dem) / 1000.0
        d = d - model
    elif int(fit.sum()) > 20:
        d = d - np.nanmedian(d[fit])
    elif good.any():
        d = d - np.nanmedian(d[good])
    return d.astype(np.float32), good


def chain_interferograms(
    displacements: list[NDArray[np.floating]],
    vmax_cm: float,
    min_valid_ratio: float = 0.7,
) -> tuple[NDArray[np.float32], list[NDArray[np.float32]]]:
    """Sum sequential 12/24-day interferograms into a cumulative displacement time series."""
    if not displacements:
        raise ValueError("displacements must not be empty")
    shape = displacements[0].shape
    cum = np.zeros(shape, dtype=np.float32)
    valid = np.zeros(shape, dtype=int)
    stack: list[NDArray[np.float32]] = []
    for d in displacements:
        cum = cum + np.nan_to_num(d).astype(np.float32)
        valid += np.isfinite(d)
        stack.append(cum.copy())
    need = max(1, int(min_valid_ratio * len(displacements)))
    final = np.where(valid >= need, cum, np.nan).astype(np.float32)
    jump = np.isfinite(final) & (np.abs(final) > max(12.0, 3.0 * vmax_cm))
    final = np.where(jump, np.nan, final).astype(np.float32)
    frames = [np.where((valid >= need) & ~jump, s, np.nan).astype(np.float32) for s in stack]
    return final, frames


def estimate_linear_rate_cm_yr(days_elapsed: NDArray[np.floating], series_cm: NDArray[np.floating]) -> float:
    """Fit an ordinary least-squares line to cumulative displacement (including day 0 = 0 cm)."""
    t = np.concatenate([[0.0], np.asarray(days_elapsed, dtype=np.float64)])
    v = np.concatenate([[0.0], np.asarray(series_cm, dtype=np.float64)])
    ok = np.isfinite(v)
    if int(ok.sum()) < 3:
        return float("nan")
    return float(np.polyfit(t[ok], v[ok], 1)[0] * 365.0)


def disc_median(
    arr: NDArray[np.floating],
    x_km: NDArray[np.floating],
    y_km: NDArray[np.floating],
    cx_km: float,
    cy_km: float,
    r_km: float,
) -> float:
    """Return spatial median within a circle of radius ``r_km`` km, or NaN if <= 3 valid pixels."""
    mask = ((x_km - cx_km) ** 2 + (y_km - cy_km) ** 2 <= r_km**2) & np.isfinite(arr)
    return float(np.nanmedian(arr[mask])) if int(mask.sum()) > 3 else float("nan")
