from __future__ import annotations

import logging
from collections.abc import Iterable

import numpy as np
import xarray as xr
from shapely.geometry.base import BaseGeometry

LOGGER = logging.getLogger(__name__)


def points_along_line(geom: BaseGeometry, spacing_m: float) -> np.ndarray:
    """Sample evenly spaced points along a line geometry including both endpoints.

    Args:
        geom: LineString or MultiLineString geometry in metres. For a
            MultiLineString, the longest component is used and a warning is logged.
        spacing_m: Maximum spacing between consecutive sample points in metres.

    Returns:
        Array of (x, y) coordinates in metres with shape (n, 2), where n >= 2.
    """
    spacing = float(spacing_m)
    if spacing <= 0.0:
        raise ValueError(f"spacing_m must be positive, got {spacing_m}.")

    if geom.geom_type == "MultiLineString":
        n_parts = len(geom.geoms)
        if n_parts == 1:
            line = geom.geoms[0]
        elif n_parts > 1:
            LOGGER.warning(
                "Received MultiLineString geometry with %d parts; using its longest component.",
                n_parts,
            )
            line = max(geom.geoms, key=lambda part: part.length)
        else:
            raise ValueError("MultiLineString geometry has no parts.")
    elif geom.geom_type == "LineString":
        line = geom
    else:
        raise ValueError(f"Expected LineString or MultiLineString, got {geom.geom_type}.")

    length = float(line.length)
    if length == 0.0:
        x0, y0 = line.coords[0][:2]
        return np.array([[x0, y0], [x0, y0]], dtype=np.float64)

    n_segments = max(1, int(np.ceil(length / spacing)))
    distances = np.linspace(0.0, length, n_segments + 1)
    coords = []
    for dist in distances:
        pt = line.interpolate(float(dist))
        coords.append((pt.x, pt.y))
    return np.asarray(coords, dtype=np.float64)


def nearest_cell_indices(
    x: np.ndarray,
    y: np.ndarray,
    px: np.ndarray,
    py: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute nearest regular-grid cell indices and an in-bounds mask.

    Args:
        x: 1D strictly increasing regularly spaced x cell centres in metres.
        y: 1D strictly increasing regularly spaced y cell centres in metres.
        px: 1D array of sample x coordinates in metres.
        py: 1D array of sample y coordinates in metres.

    Returns:
        Tuple (iy, ix, inside) where iy and ix are int64 index arrays and
        inside is a boolean mask of points falling within the grid index range.
    """
    x_arr = np.asarray(x, dtype=np.float64)
    y_arr = np.asarray(y, dtype=np.float64)
    px_arr = np.asarray(px, dtype=np.float64)
    py_arr = np.asarray(py, dtype=np.float64)

    if x_arr.size < 2 or y_arr.size < 2:
        raise ValueError("Grid coordinate arrays x and y must each have length >= 2.")

    dx = float(x_arr[1] - x_arr[0])
    dy = float(y_arr[1] - y_arr[0])
    if dx <= 0.0 or dy <= 0.0:
        raise ValueError("Grid coordinates x and y must be strictly increasing.")
    if not (np.allclose(np.diff(x_arr), dx) and np.allclose(np.diff(y_arr), dy)):
        raise ValueError("Grid coordinates x and y must be regularly spaced.")

    ix = np.rint((px_arr - x_arr[0]) / dx).astype(np.int64)
    iy = np.rint((py_arr - y_arr[0]) / dy).astype(np.int64)
    inside = (
        (ix >= 0)
        & (ix < x_arr.size)
        & (iy >= 0)
        & (iy < y_arr.size)
    )
    return iy, ix, inside


def sample_flood(
    ds: xr.Dataset,
    px: np.ndarray,
    py: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Sample flood depth and flow speed at query points over all time steps.

    Points outside the flood grid receive 0.0 for both depth and speed.

    Args:
        ds: Validated flood dataset with dims (time, y, x) and variables
            depth (m), u (m/s), and v (m/s).
        px: 1D array of query x coordinates in metres.
        py: 1D array of query y coordinates in metres.

    Returns:
        Tuple (depth, speed) of float32 arrays with shape (time, n_points),
        in metres and m/s respectively.
    """
    x = np.asarray(ds.coords["x"].values, dtype=np.float64)
    y = np.asarray(ds.coords["y"].values, dtype=np.float64)
    px_arr = np.asarray(px, dtype=np.float64)
    py_arr = np.asarray(py, dtype=np.float64)

    iy, ix, inside = nearest_cell_indices(x, y, px_arr, py_arr)

    n_time = ds.sizes["time"]
    n_points = px_arr.size
    depth = np.zeros((n_time, n_points), dtype=np.float32)
    speed = np.zeros((n_time, n_points), dtype=np.float32)

    if np.any(inside):
        depth_grid = np.asarray(ds["depth"].values, dtype=np.float32)
        u_grid = np.asarray(ds["u"].values, dtype=np.float32)
        v_grid = np.asarray(ds["v"].values, dtype=np.float32)
        iy_in = iy[inside]
        ix_in = ix[inside]
        depth[:, inside] = depth_grid[:, iy_in, ix_in]
        speed[:, inside] = np.hypot(u_grid[:, iy_in, ix_in], v_grid[:, iy_in, ix_in])

    return depth, speed


def count_multipart(geometries: Iterable[BaseGeometry]) -> int:
    """Count geometries that are MultiLineStrings with more than one part.

    Args:
        geometries: Iterable of Shapely geometries.

    Returns:
        Number of MultiLineString geometries having len(geom.geoms) > 1.
    """
    return sum(
        1
        for geom in geometries
        if geom.geom_type == "MultiLineString" and len(geom.geoms) > 1
    )
