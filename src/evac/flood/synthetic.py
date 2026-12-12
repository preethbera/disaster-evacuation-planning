"""Synthetic radial flood test fixture (NOT a physical hydrodynamic model)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np
import xarray as xr

from evac.flood.grid import grid_from_dem
from evac.flood.schema import assemble_flood_dataset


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
        params: Synthetic parameter mapping from configs/flood/synthetic.yaml.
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

    return assemble_flood_dataset(
        x_arr,
        y_arr,
        t_arr,
        depth,
        u,
        v,
        crs=crs,
        model="synthetic",
    )


def run(study_cfg: Mapping[str, Any], flood_cfg: Mapping[str, Any]) -> xr.Dataset:
    """Build grid and time axis from configs and generate the synthetic flood Dataset.

    Args:
        study_cfg: Parsed study-area configuration dictionary.
        flood_cfg: Parsed flood run configuration dictionary containing 'params'.

    Returns:
        Synthetic flood xarray Dataset with dims (time, y, x) and
        'breach_time_jst' attribute set.
    """
    params = flood_cfg["params"]
    x, y = grid_from_dem(study_cfg["paths"]["dem"], float(params["resolution_m"]))
    duration_s = float(params["duration_s"])
    interval_s = float(params["output_interval_s"])
    times_s = np.arange(0.0, duration_s + 1e-9, interval_s, dtype=np.float64)
    breach_xy = (float(study_cfg["breach"]["x"]), float(study_cfg["breach"]["y"]))
    ds = generate_synthetic_flood(
        x=x,
        y=y,
        times_s=times_s,
        breach_xy=breach_xy,
        params=params,
        crs=str(study_cfg["crs"]),
    )
    ds.attrs["breach_time_jst"] = str(study_cfg["event"]["breach_time_jst"])
    return ds
