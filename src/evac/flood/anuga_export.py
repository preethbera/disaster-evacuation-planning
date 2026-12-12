"""Converts ANUGA .sww output to the standard flood dataset of docs/flood_format.md."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import matplotlib.tri as mtri
import netCDF4
import numpy as np
import xarray as xr

from evac.flood.grid import grid_from_bounds
from evac.flood.schema import assemble_flood_dataset


def read_sww(sww_path: str | Path) -> dict[str, np.ndarray]:
    """Read an ANUGA .sww file and compute per-triangle mean quantities.

    Vertex coordinates remain in local ANUGA coordinates without adding
    xllcorner/yllcorner; the caller is responsible for applying the origin.

    Args:
        sww_path: Path to the ANUGA .sww NetCDF output file.

    Returns:
        Dictionary with 1D arrays x, y, time, integer array volumes (n_triangles, 3),
        and 2D per-triangle arrays stage, elevation, xmom, ymom with shape
        (time, n_triangles).
    """
    required = (
        "x",
        "y",
        "volumes",
        "time",
        "stage",
        "elevation",
        "xmomentum",
        "ymomentum",
    )
    with netCDF4.Dataset(Path(sww_path), mode="r") as nc:
        nc.set_auto_mask(False)  # verify on Kaggle
        existing = list(nc.variables.keys())
        missing = [name for name in required if name not in nc.variables]
        if missing:
            raise ValueError(
                f"Missing required SWW variable(s) {missing}. Existing variables: {existing}"
            )

        node_x = np.asarray(nc.variables["x"][:], dtype=np.float64)  # verify on Kaggle
        node_y = np.asarray(nc.variables["y"][:], dtype=np.float64)  # verify on Kaggle
        volumes = np.asarray(nc.variables["volumes"][:], dtype=np.int64)  # verify on Kaggle
        times_s = np.asarray(nc.variables["time"][:], dtype=np.float64)  # verify on Kaggle

        stage_v = np.asarray(nc.variables["stage"][:], dtype=np.float64)  # verify on Kaggle
        elev_v = np.asarray(nc.variables["elevation"][:], dtype=np.float64)  # verify on Kaggle
        xmom_v = np.asarray(nc.variables["xmomentum"][:], dtype=np.float64)  # verify on Kaggle
        ymom_v = np.asarray(nc.variables["ymomentum"][:], dtype=np.float64)  # verify on Kaggle

    stage = stage_v[:, volumes].mean(axis=-1)  # verify on Kaggle
    xmom = xmom_v[:, volumes].mean(axis=-1)  # verify on Kaggle
    ymom = ymom_v[:, volumes].mean(axis=-1)  # verify on Kaggle

    if elev_v.ndim == 1:  # verify on Kaggle
        elev_tri = elev_v[volumes].mean(axis=-1)  # verify on Kaggle
        elevation = np.broadcast_to(elev_tri[None, :], stage.shape)
    elif elev_v.ndim == 2:
        elevation = elev_v[:, volumes].mean(axis=-1)  # verify on Kaggle
    else:
        raise ValueError(f"Expected 1D or 2D 'elevation' array, got shape {elev_v.shape}.")

    return {
        "x": node_x,
        "y": node_y,
        "volumes": volumes,
        "time": times_s,
        "stage": stage,
        "elevation": elevation,
        "xmom": xmom,
        "ymom": ymom,
    }


def depth_and_velocity(
    stage: np.ndarray,
    elevation: np.ndarray,
    xmom: np.ndarray,
    ymom: np.ndarray,
    epsilon_depth_m: float,
    dry_depth_m: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute water depth (m) and velocity components u, v (m/s) from SWW quantities.

    Args:
        stage: Water surface elevation array in metres.
        elevation: Bed elevation array in metres.
        xmom: x-momentum (depth * u) in m^2/s.
        ymom: y-momentum (depth * v) in m^2/s.
        epsilon_depth_m: Minimum depth floor in metres used in velocity division.
        dry_depth_m: Depth threshold in metres below which cells are set to dry (0).

    Returns:
        Tuple (depth, u, v) of arrays matching the input shape.
    """
    depth = np.maximum(
        np.asarray(stage, dtype=np.float64) - np.asarray(elevation, dtype=np.float64),
        0.0,
    )
    safe_depth = np.maximum(depth, float(epsilon_depth_m))
    u = np.asarray(xmom, dtype=np.float64) / safe_depth
    v = np.asarray(ymom, dtype=np.float64) / safe_depth

    dry_mask = depth < float(dry_depth_m)
    depth = np.where(dry_mask, 0.0, depth)
    u = np.where(dry_mask, 0.0, u)
    v = np.where(dry_mask, 0.0, v)
    return depth, u, v


def triangle_index_grid(
    node_x: np.ndarray,
    node_y: np.ndarray,
    volumes: np.ndarray,
    grid_x: np.ndarray,
    grid_y: np.ndarray,
) -> np.ndarray:
    """Find the mesh triangle index containing each regular-grid cell centre.

    Args:
        node_x: 1D triangle vertex x coordinates in local metres.
        node_y: 1D triangle vertex y coordinates in local metres.
        volumes: Triangle vertex index array of shape (n_triangles, 3).
        grid_x: 1D grid cell-centre x coordinates in local metres.
        grid_y: 1D grid cell-centre y coordinates in local metres.

    Returns:
        2D int64 array of shape (len(grid_y), len(grid_x)) with triangle indices
        or -1 for cells outside the triangulation.
    """
    triangulation = mtri.Triangulation(node_x, node_y, triangles=volumes)
    trifinder = triangulation.get_trifinder()
    gx, gy = np.meshgrid(grid_x, grid_y)
    return np.asarray(trifinder(gx, gy), dtype=np.int64)


def regrid(values_tri: np.ndarray, tri_index: np.ndarray) -> np.ndarray:
    """Map per-triangle timeseries values onto a regular grid via piecewise-constant lookup.

    Cells with tri_index == -1 receive 0.0.

    Args:
        values_tri: Per-triangle array of shape (time, n_triangles).
        tri_index: 2D int triangle index grid of shape (ny, nx).

    Returns:
        3D array of shape (time, ny, nx).
    """
    valid = tri_index >= 0
    if not np.any(valid):
        return np.zeros((values_tri.shape[0], *tri_index.shape), dtype=values_tri.dtype)

    safe_idx = np.where(valid, tri_index, 0)
    out = values_tri[:, safe_idx]
    return np.where(valid[None, :, :], out, 0.0)


def to_flood_dataset(
    sww_path: str | Path,
    study_cfg: Mapping[str, Any],
    flood_cfg: Mapping[str, Any],
) -> xr.Dataset:
    """Convert an ANUGA .sww file to an xarray Dataset matching docs/flood_format.md.

    Args:
        sww_path: Path to the ANUGA .sww output file.
        study_cfg: Study-area configuration mapping (provides crs and breach_time_jst).
        flood_cfg: ANUGA flood configuration mapping (provides domain and export settings).

    Returns:
        Standardized flood xarray Dataset in absolute UTM coordinates with dims
        (time, y, x) and float32 variables depth, u, and v.
    """
    sww = read_sww(sww_path)

    domain_cfg = flood_cfg["domain"]
    x0 = float(domain_cfg["x_min_m"])
    y0 = float(domain_cfg["y_min_m"])
    width = float(domain_cfg["x_max_m"]) - x0
    height = float(domain_cfg["y_max_m"]) - y0

    export_cfg = flood_cfg["export"]
    local_x, local_y = grid_from_bounds(
        0.0,
        0.0,
        width,
        height,
        float(export_cfg["resolution_m"]),
    )

    depth_tri, u_tri, v_tri = depth_and_velocity(
        sww["stage"],
        sww["elevation"],
        sww["xmom"],
        sww["ymom"],
        float(export_cfg["epsilon_depth_m"]),
        float(export_cfg["dry_depth_m"]),
    )
    tri_index = triangle_index_grid(
        sww["x"],
        sww["y"],
        sww["volumes"],
        local_x,
        local_y,
    )

    depth = regrid(depth_tri, tri_index)
    u = regrid(u_tri, tri_index)
    v = regrid(v_tri, tri_index)

    utm_x = local_x + x0
    utm_y = local_y + y0

    return assemble_flood_dataset(
        x=utm_x,
        y=utm_y,
        times_s=sww["time"],
        depth=depth,
        u=u,
        v=v,
        crs=str(study_cfg["crs"]),
        model="anuga",
        breach_time_jst=str(study_cfg["event"]["breach_time_jst"]),
    )
