"""Unit tests for pure InSAR phase correction and chaining in ``nisearth.core.insar``."""

import numpy as np
from nisearth.core.insar import (
    PHASE_TO_CM,
    chain_interferograms,
    correct_interferogram,
    disc_median,
    estimate_linear_rate_cm_yr,
)


def test_correct_interferogram_removes_orbital_ramp_and_preserves_bowl() -> None:
    h, w = 64, 64
    x_1d = np.linspace(-20.0, 20.0, w)
    y_1d = np.linspace(-20.0, 20.0, h)
    x_km, y_km = np.meshgrid(x_1d, y_1d)
    dem = 500.0 + 10.0 * x_km + 5.0 * y_km

    # True subsidence bowl (-6 cm) centered at (0, 0), excluded during plane+DEM fit
    bowl_cm = -6.0 * np.exp(-(x_km**2 + y_km**2) / (2.0 * 3.0**2))
    ramp_cm = 1.5 + 0.08 * x_km - 0.05 * y_km + 0.4 * (dem / 1000.0)
    total_cm = bowl_cm + ramp_cm
    unw = (-total_cm / PHASE_TO_CM).astype(np.float32)

    coh = np.full((h, w), 0.85, dtype=np.float32)
    cc = np.ones((h, w), dtype=np.float32)
    # Add a disconnected small island with a 2*pi jump that must be masked out
    cc[0:3, 0:3] = 2.0
    unw[0:3, 0:3] += 2.0 * np.pi
    excl = (x_km**2 + y_km**2) <= 10.0**2

    disp, good = correct_interferogram(unw, coh, cc, None, dem, x_km, y_km, excl, detrend="ramp")
    assert not good[0, 0]
    assert abs(float(disp[32, 32]) - (-6.0)) < 0.25
    assert float(np.nanstd(disp[~excl])) < 0.05


def test_correct_interferogram_offset_and_x_dem_modes() -> None:
    x_km, y_km = np.meshgrid(np.linspace(-10, 10, 30), np.linspace(-10, 10, 30))
    dem = np.full_like(x_km, 1000.0)
    unw = np.full_like(x_km, -2.0 / PHASE_TO_CM, dtype=np.float32)  # +2 cm uniform offset
    coh = np.full_like(x_km, 0.9, dtype=np.float32)
    cc = np.ones_like(x_km, dtype=np.float32)
    excl = np.zeros_like(x_km, dtype=bool)
    excl[12:18, 12:18] = True

    disp_off, _ = correct_interferogram(unw, coh, cc, None, dem, x_km, y_km, excl, detrend="offset")
    assert np.allclose(disp_off, 0.0, atol=1e-4)

    disp_xdem, _ = correct_interferogram(unw, coh, cc, None, dem, x_km, y_km, excl, detrend="x_dem")
    assert np.allclose(disp_xdem, 0.0, atol=1e-4)


def test_chain_interferograms_and_linear_rate() -> None:
    d1 = np.full((8, 8), -1.0, dtype=np.float32)
    d2 = np.full((8, 8), -1.0, dtype=np.float32)
    d3 = np.full((8, 8), -1.0, dtype=np.float32)
    d2[0, 0] = np.nan
    d3[0, 0] = np.nan  # missing 2/3 -> 33% valid (< 0.7 threshold)
    d1[1, 1] = -20.0  # unwrapping jump (> max(12, 3 * 4))

    final, frames = chain_interferograms([d1, d2, d3], vmax_cm=4.0, min_valid_ratio=0.7)
    assert len(frames) == 3
    assert np.isnan(final[0, 0])
    assert np.isnan(final[1, 1])
    assert abs(float(final[4, 4]) - (-3.0)) < 1e-5

    rate = estimate_linear_rate_cm_yr(np.array([12.0, 24.0, 36.0]), np.array([-1.0, -2.0, -3.0]))
    assert abs(rate - (-365.0 / 12.0)) < 1e-4

    x_km, y_km = np.meshgrid(np.linspace(-2, 2, 8), np.linspace(-2, 2, 8))
    assert abs(disc_median(final, x_km, y_km, 0.0, 0.0, 1.5) - (-3.0)) < 1e-5
