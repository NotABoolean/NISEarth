"""Shared RGBA rendering and WebP/PNG export utilities for SAR and InSAR products."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image


def save_webp(
    arr_rgba: NDArray[np.floating] | NDArray[np.uint8],
    path: Path,
    *,
    max_w: int = 2000,
    quality: int = 80,
    resample: Image.Resampling = Image.Resampling.BOX,
) -> None:
    """Save an RGBA matrix as lossy WebP (radar speckle compresses poorly in PNG)."""
    im = Image.fromarray(np.clip(arr_rgba, 0, 255).astype(np.uint8), "RGBA")
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), resample)
    im.save(path.with_suffix(".webp"), "WEBP", quality=quality, method=5)


def gray_webp(db: NDArray[np.floating], path: Path, lo: float, hi: float, *, max_w: int = 2000) -> None:
    """Render single-band backscatter (dB) as grayscale RGBA WebP."""
    g = np.clip((db - lo) / (hi - lo), 0, 1)
    a = np.where(np.isfinite(db), 255, 0).astype(np.uint8)
    g8 = (np.nan_to_num(g) * 255).astype(np.uint8)
    save_webp(np.dstack([g8, g8, g8, a]), path, max_w=max_w)


def rgb_webp(
    hh: NDArray[np.floating],
    hv: NDArray[np.floating],
    path: Path,
    lims: tuple[tuple[float, float], tuple[float, float], tuple[float, float]],
    *,
    max_w: int = 2000,
) -> None:
    """Render classic SAR false-color composite (R=HH, G=HV, B=HH-HV) as WebP."""
    ratio = hh - hv
    chans = [np.clip((c - lo) / (hi - lo), 0, 1) for c, (lo, hi) in zip((hh, hv, ratio), lims, strict=True)]
    a = np.where(np.isfinite(hh), 255, 0).astype(np.uint8)
    rgb = [(np.nan_to_num(c) * 255).astype(np.uint8) for c in chans]
    save_webp(np.dstack([*rgb, a]), path, max_w=max_w)


def diverging_webp(delta: NDArray[np.floating], path: Path, span: float = 6.0, *, max_w: int = 2000) -> None:
    """Render signed dB change (blue=drop, red=rise, transparent near zero) as WebP."""
    t = np.clip(np.nan_to_num(delta) / span, -1, 1)
    r = np.where(t > 0, 255, 255 * (1 + t))
    g = 255 * (1 - np.abs(t)) * 0.85 + 40 * (t > 0)
    b = np.where(t < 0, 255, 255 * (1 - t))
    alpha = np.clip(np.abs(t) * 1.6, 0, 1) * 235
    alpha[~np.isfinite(delta)] = 0
    save_webp(np.dstack([r, g, b, alpha]), path, max_w=max_w)


def mask_png(
    mask: NDArray[np.bool_], path: Path, color: tuple[int, int, int], *, max_w: int = 2000, alpha: int = 210
) -> None:
    """Render a crisp binary mask as transparent RGBA PNG."""
    rgba = np.zeros((*mask.shape, 4), dtype=np.uint8)
    rgba[mask] = (*color, alpha)
    im = Image.fromarray(rgba, "RGBA")
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.Resampling.NEAREST)
    im.save(path, optimize=True)


def colorize_disp(d: NDArray[np.floating], vmax: float) -> NDArray[np.float64]:
    """Colorize LOS displacement (red=away/subsidence, blue=toward/uplift)."""
    t = np.clip(np.nan_to_num(d) / vmax, -1, 1)
    r = np.where(t < 0, 255, 255 * (1 - t))
    g = 255 * (1 - np.abs(t)) * 0.9
    b = np.where(t > 0, 255, 255 * (1 + t))
    r = np.where(t < 0, 255 - 40 * np.abs(t), r)
    a = (0.25 + 0.75 * np.clip(np.abs(t) * 1.4, 0, 1)) * 235
    a[~np.isfinite(d)] = 0
    return np.dstack([r, g, b, a])


def colorize_fringes(d: NDArray[np.floating], cycle: float) -> NDArray[np.float64]:
    """Wrap displacement into cyclic rainbow fringes of ``cycle`` cm."""
    ph = np.mod(np.nan_to_num(d) / cycle, 1.0)
    h6 = ph * 6.0
    i = np.floor(h6).astype(int) % 6
    f = h6 - np.floor(h6)
    q, tt = 1.0 - f, f
    lut = [(1.0, tt, 0.0), (q, 1.0, 0.0), (0.0, 1.0, tt), (0.0, q, 1.0), (tt, 0.0, 1.0), (1.0, 0.0, q)]
    rgb = np.zeros((*d.shape, 3), dtype=np.float64)
    for k, (rc, gc, bc) in enumerate(lut):
        m = i == k
        for c, v in enumerate((rc, gc, bc)):
            rgb[..., c][m] = v if np.isscalar(v) else v[m]
    rgb = 40.0 + rgb * 200.0
    a = np.where(np.isfinite(d), 215.0, 0.0)
    return np.dstack([rgb, a])


def colorize_coh(c: NDArray[np.floating]) -> NDArray[np.float64]:
    """Colorize interferometric coherence in [0, 1]."""
    t = np.clip(np.nan_to_num(c), 0.0, 1.0)
    r = 30.0 + 225.0 * t
    g = 20.0 + 200.0 * t**1.4
    b = 70.0 + 60.0 * t - 40.0 * t**2
    a = np.where(np.isfinite(c), 225.0, 0.0)
    return np.dstack([r, g, b, a])
