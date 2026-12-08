"""Unit tests for pure SAR signal processing and mask detection in ``nisearth.core.sar``."""

import numpy as np
from nisearth.core.sar import (
    clean_binary_mask,
    contrast_stretch,
    db_to_power,
    detect_fire_mask,
    detect_flood_mask,
    lee_filter,
    mean_db,
    power_to_db,
)


def test_db_power_roundtrip_preserves_nans() -> None:
    db = np.array([-20.0, -10.0, 0.0, np.nan], dtype=np.float32)
    pwr = db_to_power(db)
    assert np.isnan(pwr[-1])
    assert np.allclose(pwr[:3], [0.01, 0.1, 1.0], atol=1e-6)
    back = power_to_db(pwr)
    assert np.isnan(back[-1])
    assert np.allclose(back[:3], db[:3], atol=1e-5)


def test_lee_filter_preserves_constant_surface_and_reduces_speckle() -> None:
    const = np.full((24, 24), -12.5, dtype=np.float32)
    const[0, 0] = np.nan
    out = lee_filter(const, size=5)
    assert np.isnan(out[0, 0])
    assert np.allclose(out[2:-2, 2:-2], -12.5, atol=1e-4)

    rng = np.random.default_rng(7)
    noisy = -10.0 + rng.normal(0.0, 2.5, size=(48, 48)).astype(np.float32)
    filtered = lee_filter(noisy, size=5)
    assert float(np.std(filtered)) < float(np.std(noisy))


def test_mean_db_averages_in_linear_power_not_arithmetic_db() -> None:
    # 0 dB (power=1) and -10 dB (power=0.1) -> linear mean 0.55 -> -2.596 dB (NOT -5.0 dB)
    arr = np.array([[0.0, -10.0]], dtype=np.float32)
    mask = np.array([[True, True]])
    m = mean_db(arr, mask)
    assert m is not None
    assert abs(m - (-2.59637)) < 1e-3


def test_detect_fire_mask_distinguishes_burn_from_harvest() -> None:
    d_hh = np.zeros((40, 40), dtype=np.float32)
    d_hv = np.zeros((40, 40), dtype=np.float32)
    # Burn patch: HV drops strongly (-2 dB), HH stays stable (0 dB)
    d_hv[4:20, 4:20] = -2.0
    # Harvest patch: both HV and HH drop (-3 dB)
    d_hv[24:36, 24:36] = -3.0
    d_hh[24:36, 24:36] = -3.0

    mask = detect_fire_mask(d_hh, d_hv, smooth_px=5)
    assert mask[10, 10]
    assert not mask[30, 30]


def test_detect_flood_mask_and_clean() -> None:
    hh_before = np.full((32, 32), -7.0, dtype=np.float32)
    hh_after = np.full((32, 32), -7.0, dtype=np.float32)
    hh_after[8:24, 8:24] = -18.0
    mask, water_b, water_a, thr = detect_flood_mask(hh_before, hh_after, water_db=-14.0)
    assert thr == -14.0
    assert not water_b.any()
    assert water_a[16, 16]
    cleaned = clean_binary_mask(mask, min_size=10)
    assert cleaned[16, 16]
    lo, hi = contrast_stretch(hh_after.ravel())
    assert lo < hi
