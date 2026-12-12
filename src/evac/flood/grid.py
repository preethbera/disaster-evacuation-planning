from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio


def grid_from_bounds(
    x_min: float,
    y_min: float,
    x_max: float,
    y_max: float,
    resolution_m: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Build strictly increasing cell-centre x and y coordinates covering bounds.

    Args:
        x_min: Minimum x coordinate in metres.
        y_min: Minimum y coordinate in metres.
        x_max: Maximum x coordinate in metres.
        y_max: Maximum y coordinate in metres.
        resolution_m: Target grid spacing in metres.

    Returns:
        Tuple of 1D float64 coordinate arrays (x, y) in metres, with y ordered
        south to north.
    """
    res = float(resolution_m)
    if res <= 0.0:
        raise ValueError(f"resolution_m must be positive, got {resolution_m}.")

    nx = int(np.ceil((float(x_max) - float(x_min)) / res))
    ny = int(np.ceil((float(y_max) - float(y_min)) / res))
    x = float(x_min) + (np.arange(nx, dtype=np.float64) + 0.5) * res
    y = float(y_min) + (np.arange(ny, dtype=np.float64) + 0.5) * res
    return x, y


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
    with rasterio.open(Path(dem_path)) as src:
        bounds = src.bounds

    return grid_from_bounds(
        bounds.left,
        bounds.bottom,
        bounds.right,
        bounds.top,
        resolution_m,
    )
