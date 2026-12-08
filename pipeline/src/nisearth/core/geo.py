"""Pure coordinate-grid and metric area helpers (WGS84 / EPSG:4326)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from rasterio.transform import Affine, from_bounds

METERS_PER_DEG_LON = 111_320.0
METERS_PER_DEG_LAT = 110_574.0


def common_grid(bbox: tuple[float, float, float, float], res_deg: float = 0.0002) -> tuple[Affine, int, int]:
    """Compute affine transform, width, and height for a regular EPSG:4326 grid."""
    lon0, lat0, lon1, lat1 = bbox
    width = int(round((lon1 - lon0) / res_deg))
    height = int(round((lat1 - lat0) / res_deg))
    return from_bounds(lon0, lat0, lon1, lat1, width, height), width, height


def pixel_area_km2(bbox: tuple[float, float, float, float], shape: tuple[int, int]) -> float:
    """Approximate pixel area in km^2 at the center latitude of ``bbox``."""
    lon0, lat0, lon1, lat1 = bbox
    height, width = shape
    lat_rad = np.deg2rad((lat0 + lat1) / 2.0)
    dx_km = (lon1 - lon0) / width * (METERS_PER_DEG_LON / 1000.0) * float(np.cos(lat_rad))
    dy_km = (lat1 - lat0) / height * (METERS_PER_DEG_LAT / 1000.0)
    return float(dx_km * dy_km)


def pixel_area_ha_from_transform(transform: Affine, lat_deg: float) -> float:
    """Approximate pixel area in hectares from an EPSG:4326 affine transform."""
    dx = abs(float(transform.a))
    dy = abs(float(transform.e))
    lat_rad = float(np.radians(lat_deg))
    return (dx * METERS_PER_DEG_LON * float(np.cos(lat_rad))) * (dy * 110_570.0) / 1e4


def km_grid(
    bbox: tuple[float, float, float, float], res_deg: float
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Return local kilometer meshgrid ``(X, Y, lon, lat)`` centered on ``bbox``."""
    tr, width, height = common_grid(bbox, res_deg=res_deg)
    lon = tr.c + (np.arange(width) + 0.5) * tr.a
    lat = tr.f + (np.arange(height) + 0.5) * tr.e
    lat0 = (bbox[1] + bbox[3]) / 2.0
    x_km, y_km = np.meshgrid(
        (lon - lon.mean()) * 111.32 * np.cos(np.radians(lat0)),
        (lat - lat.mean()) * 110.57,
    )
    return x_km, y_km, lon, lat
