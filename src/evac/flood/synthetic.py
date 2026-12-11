from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
import xarray as xr


def grid_from_dem(
    dem_path: str | Path,
    resolution_m: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Build strictly increasing cell-centre x and y coordinates covering DEM bounds.

    Args:
        dem_path: Path to the reference DEM raster.
        resolution_m: Target grid spacing in metres.

    Returns:
        Tuple of 1D float64 coordinate arrays (x, y) in metres, with y ordered
        south to north.
    """
    res = float(resolution_m)
    if res <= 0.0:
        raise ValueError(f"resolution_m must be positive, got {resolution_m}.")

    with rasterio.open(Path(dem_path)) as src:
        bounds = src.bounds

    nx = int(np.ceil((bounds.right - bounds.left) / res))
    ny = int(np.ceil((bounds.top - bounds.bottom) / res))
    x = bounds.left + (np.arange(nx, dtype=np.float64) + 0.5) * res
    y = bounds.bottom + (np.arange(ny, dtype=np.float64) + 0.5) * res
    return x, y


def _distance_grid(
    x: np.ndarray,
    y: np.ndarray,
    breach_xy: tuple[float, float],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute coordinate offsets and Euclidean distance from the breach point.

    Args:
        x: 1D x cell-centre coordinates in metres.
        y: 1D y cell-centre coordinates in metres.
        breach_xy: Breach coordinates (x, y) in metres.

    Returns:
        Tuple (dx, dy, r) in metres, where r has shape (len(y), len(x)).
    """
    bx, by = breach_xy
    dx = x[None, :] - float(bx)
    dy = y[:, None] - float(by)
    r = np.hypot(dx, dy)
    return dx, dy, r


def _time_factor(
    times_s: np.ndarray,
    r: np.ndarray,
    params: Mapping[str, Any],
) -> np.ndarray:
    """Compute combined arrival ramp and linear recession factor over (time, y, x).

    Args:
        times_s: 1D array of simulation times in seconds since breach.
        r: 2D distance grid from breach in metres, shape (len(y), len(x)).
        params: Synthetic flood parameters dictionary.

    Returns:
        3D array of dimensionless temporal factors in [0, 1], shape (time, y, x).
    """
    front_speed = float(params["front_speed_ms"])
    rise_time = float(params["rise_time_s"])
    recession_start = float(params["recession_start_s"])
    if front_speed <= 0.0:
        raise ValueError(f"front_speed_ms must be positive, got {front_speed}.")
    if rise_time <= 0.0:
        raise ValueError(f"rise_time_s must be positive, got {rise_time}.")
    if times_s.size == 0:
        raise ValueError("times_s must not be empty.")

    arrival = r / front_speed
    ramp = np.clip((times_s[:, None, None] - arrival[None, :, :]) / rise_time, 0.0, 1.0)

    t_end = float(times_s[-1])
    if t_end > recession_start:
        recession = np.where(
            times_s <= recession_start,
            1.0,
            np.clip(
                1.0 - (times_s - recession_start) / (t_end - recession_start),
                0.0,
                1.0,
            ),
        )
    else:
        recession = np.ones_like(times_s, dtype=np.float64)

    return ramp * recession[:, None, None]


def _assemble_dataset(
    x: np.ndarray,
    y: np.ndarray,
    times_s: np.ndarray,
    depth: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    crs: str,
) -> xr.Dataset:
    """Package flood arrays into an xarray Dataset matching the flood schema.

    Args:
        x: 1D x coordinates in metres.
        y: 1D y coordinates in metres.
        times_s: 1D time coordinates in seconds since breach.
        depth: 3D water depth array in metres, shape (time, y, x).
        u: 3D x-velocity array in m/s, shape (time, y, x).
        v: 3D y-velocity array in m/s, shape (time, y, x).
        crs: Projected CRS string (for example, 'EPSG:32654').

    Returns:
        xarray Dataset with float32 depth, u, v and required global attributes.
    """
    return xr.Dataset(
        data_vars={
            "depth": (("time", "y", "x"), depth.astype(np.float32), {"units": "m"}),
            "u": (("time", "y", "x"), u.astype(np.float32), {"units": "m/s"}),
            "v": (("time", "y", "x"), v.astype(np.float32), {"units": "m/s"}),
        },
        coords={
            "time": ("time", times_s.astype(np.float64), {"units": "s"}),
            "y": ("y", y.astype(np.float64), {"units": "m"}),
            "x": ("x", x.astype(np.float64), {"units": "m"}),
        },
        attrs={"crs": crs, "model": "synthetic"},
    )


def generate_synthetic_flood(
    x: np.ndarray,
    y: np.ndarray,
    times_s: np.ndarray,
    breach_xy: tuple[float, float],
    params: Mapping[str, Any],
    crs: str,
) -> xr.Dataset:
    """Generate a deterministic radial synthetic flood fixture Dataset.

    Args:
        x: 1D strictly increasing x cell centres in metres.
        y: 1D strictly increasing y cell centres in metres.
        times_s: 1D time steps in seconds since breach.
        breach_xy: Breach coordinates (x, y) in metres.
        params: Synthetic parameter mapping from configs/flood.yaml.
        crs: Projected CRS string.

    Returns:
        xarray Dataset with dims (time, y, x), float32 depth (m), u (m/s),
        v (m/s), and global attrs crs and model='synthetic'.
    """
    x_arr = np.asarray(x, dtype=np.float64)
    y_arr = np.asarray(y, dtype=np.float64)
    t_arr = np.asarray(times_s, dtype=np.float64)

    dx, dy, r = _distance_grid(x_arr, y_arr, breach_xy)
    factor = _time_factor(t_arr, r, params)

    depth = (
        float(params["peak_depth_m"])
        * np.exp(-r / float(params["depth_decay_length_m"]))[None, :, :]
        * factor
    )
    speed = (
        float(params["peak_speed_ms"])
        * np.exp(-r / float(params["speed_decay_length_m"]))[None, :, :]
        * factor
    )

    safe_r = np.where(r > 0.0, r, 1.0)
    ux_unit = np.where(r > 0.0, dx / safe_r, 0.0)
    uy_unit = np.where(r > 0.0, dy / safe_r, 0.0)
    u = speed * ux_unit[None, :, :]
    v = speed * uy_unit[None, :, :]

    dry_mask = depth < float(params["dry_depth_m"])
    depth = np.where(dry_mask, 0.0, depth)
    u = np.where(dry_mask, 0.0, u)
    v = np.where(dry_mask, 0.0, v)

    return _assemble_dataset(x_arr, y_arr, t_arr, depth, u, v, crs)
