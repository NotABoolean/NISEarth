"""Pure SAR backscatter signal processing, speckle filtering, and change-mask detection."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy.ndimage import binary_closing, binary_opening, uniform_filter
from skimage.filters import threshold_otsu
from skimage.morphology import disk, remove_small_objects


def db_to_power(db: NDArray[np.floating]) -> NDArray[np.float32]:
    """Convert backscatter in decibels (dB) to linear power, preserving NaNs."""
    valid = np.isfinite(db)
    out = np.full(db.shape, np.nan, dtype=np.float32)
    out[valid] = np.power(10.0, db[valid] / 10.0, dtype=np.float64).astype(np.float32)
    return out


def power_to_db(power: NDArray[np.floating], floor: float = 1e-6) -> NDArray[np.float32]:
    """Convert linear power to decibels (dB), clamping strictly positive values and preserving NaNs."""
    valid = np.isfinite(power) & (power > 0)
    out = np.full(power.shape, np.nan, dtype=np.float32)
    out[valid] = (10.0 * np.log10(np.maximum(power[valid], floor))).astype(np.float32)
    return out


def lee_filter(db: NDArray[np.floating], size: int = 5) -> NDArray[np.float32]:
    """Apply an adaptive Lee speckle filter in linear power space and return dB."""
    lin = np.where(np.isfinite(db), np.power(10.0, np.where(np.isfinite(db), db, 0.0) / 10.0), np.nan)
    valid = np.isfinite(lin)
    if not valid.any():
        return np.full(db.shape, np.nan, dtype=np.float32)
    x = np.where(valid, lin, 0.0).astype(np.float64)
    n = uniform_filter(valid.astype(np.float64), size)
    mean = uniform_filter(x, size) / np.maximum(n, 1e-6)
    sq = uniform_filter(x * x, size) / np.maximum(n, 1e-6)
    var = np.maximum(sq - mean**2, 0.0)
    ratio = np.where(valid, var / np.maximum(mean**2, 1e-12), np.nan)
    noise = float(np.nanmean(ratio)) * mean**2
    k = var / np.maximum(var + noise, 1e-12)
    out = mean + k * (x - mean)
    out[~valid] = np.nan
    with np.errstate(divide="ignore", invalid="ignore"):
        res = 10.0 * np.log10(np.maximum(out, 1e-6))
    res[~valid] = np.nan
    return res.astype(np.float32)


def mean_db(db: NDArray[np.floating], mask: NDArray[np.bool_]) -> float | None:
    """Compute the physical mean backscatter in dB by averaging in linear power first."""
    v = db[mask & np.isfinite(db)]
    if not v.size:
        return None
    return float(10.0 * np.log10(np.mean(np.power(10.0, v / 10.0))))


def nan_smooth(x: NDArray[np.floating], k: int) -> NDArray[np.float64]:
    """Compute a k-by-k boxcar mean ignoring NaN pixels."""
    valid = np.isfinite(x)
    num = uniform_filter(np.nan_to_num(x).astype(np.float64), k)
    den = np.maximum(uniform_filter(valid.astype(np.float64), k), 1e-6)
    return num / den


def contrast_stretch(vals: NDArray[np.floating]) -> tuple[float, float]:
    """Return symmetric [lo, hi] display limits centered on the median."""
    lo, med = np.percentile(vals, [2, 50])
    return (float(lo), float(2.0 * med - lo))


def detect_flood_mask(
    hh_before: NDArray[np.floating],
    hh_after: NDArray[np.floating],
    *,
    water_db: float | None = None,
    drop_db: float = -3.0,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_], float]:
    """Detect newly flooded water via Otsu (or manual dB) threshold plus negative HH drop."""
    valid = np.isfinite(hh_before) & np.isfinite(hh_after)
    if water_db is not None:
        thr = float(water_db)
    else:
        sample = hh_after[valid]
        filtered = sample[(sample > -35.0) & (sample < 5.0)]
        thr = float(threshold_otsu(filtered if filtered.size else sample))
    water_after = valid & (hh_after < thr)
    water_before = valid & (hh_before < thr)
    mask = water_after & ((hh_after - hh_before) < drop_db)
    return mask, water_before, water_after, thr


def detect_fire_mask(
    d_hh: NDArray[np.floating],
    d_hv: NDArray[np.floating],
    *,
    smooth_px: int = 15,
    hv_drop_db: float = -0.6,
    hh_floor_db: float = -1.2,
) -> NDArray[np.bool_]:
    """Detect burn scars: volume scattering (HV) drops while trunk/ground HH stays above floor."""
    valid = np.isfinite(d_hh) & np.isfinite(d_hv)
    return valid & (nan_smooth(d_hv, smooth_px) < hv_drop_db) & (nan_smooth(d_hh, smooth_px) > hh_floor_db)


def detect_landslide_mask(d_hv: NDArray[np.floating], *, smooth_px: int = 9) -> NDArray[np.bool_]:
    """Detect abrupt landslide/GLOF debris scars via HV backscatter drop."""
    valid = np.isfinite(d_hv)
    return valid & (nan_smooth(d_hv, smooth_px) < -1.3) & (d_hv < -1.5)


def detect_lava_mask(
    d_hh: NDArray[np.floating],
    d_hv: NDArray[np.floating],
    near: NDArray[np.bool_],
    *,
    min_db: float = 2.5,
    smooth_px: int = 5,
) -> NDArray[np.bool_]:
    """Detect fresh rough lava flows as co-located HH and HV brightness increases near crater."""
    valid = np.isfinite(d_hh) & np.isfinite(d_hv)
    return valid & near & (nan_smooth(d_hh, smooth_px) > min_db) & (nan_smooth(d_hv, smooth_px) > min_db)


def detect_debris_mask(
    d_hh: NDArray[np.floating],
    d_hv: NDArray[np.floating],
    near_river: NDArray[np.bool_],
    *,
    min_db: float,
    smooth_px: int = 3,
) -> NDArray[np.bool_]:
    """Detect scoured river channels from strong absolute HH or HV changes within river buffer."""
    valid = np.isfinite(d_hh) & np.isfinite(d_hv)
    s_hh, s_hv = nan_smooth(d_hh, smooth_px), nan_smooth(d_hv, smooth_px)
    return valid & near_river & ((np.abs(s_hh) > min_db) | (np.abs(s_hv) > min_db))


def clean_binary_mask(mask: NDArray[np.bool_], min_size: int) -> NDArray[np.bool_]:
    """Apply morphological opening/closing and drop small isolated speckle regions."""
    cleaned = binary_opening(mask, disk(1))
    cleaned = binary_closing(cleaned, disk(2))
    return remove_small_objects(cleaned, max_size=min_size)
