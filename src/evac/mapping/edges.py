from __future__ import annotations

from collections.abc import Callable, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr

from evac.mapping.sampling import points_along_line, sample_flood


def _reduce_min(
    values: np.ndarray,
    starts: np.ndarray,
    counts: np.ndarray,
) -> np.ndarray:
    """Reduce (time, n_points) to (time, n_edges) using per-edge minimum."""
    if starts.size == 0:
        return np.empty((values.shape[0], 0), dtype=values.dtype)
    return np.minimum.reduceat(values, starts, axis=1)


def _reduce_max(
    values: np.ndarray,
    starts: np.ndarray,
    counts: np.ndarray,
) -> np.ndarray:
    """Reduce (time, n_points) to (time, n_edges) using per-edge maximum."""
    if starts.size == 0:
        return np.empty((values.shape[0], 0), dtype=values.dtype)
    return np.maximum.reduceat(values, starts, axis=1)


def _reduce_mean(
    values: np.ndarray,
    starts: np.ndarray,
    counts: np.ndarray,
) -> np.ndarray:
    """Reduce (time, n_points) to (time, n_edges) using per-edge mean."""
    if starts.size == 0:
        return np.empty((values.shape[0], 0), dtype=np.float32)
    sums = np.add.reduceat(values, starts, axis=1)
    return (sums / counts[None, :]).astype(np.float32)


STATISTICS: dict[str, Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]] = {
    "min": _reduce_min,
    "max": _reduce_max,
    "mean": _reduce_mean,
}


def build_edge_points(
    edges_gdf: gpd.GeoDataFrame,
    spacing_m: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Sample points along all road edges and return concatenated coordinates and slices.

    Args:
        edges_gdf: GeoDataFrame of road edge geometries in a projected CRS (metres).
        spacing_m: Maximum sample spacing along each edge in metres.

    Returns:
        Tuple (px, py, starts, counts) where px and py are 1D float64 point
        coordinate arrays in metres, starts holds the starting index per edge,
        and counts holds the number of sample points per edge.
    """
    point_chunks: list[np.ndarray] = []
    counts_list: list[int] = []

    for geom in edges_gdf.geometry:
        pts = points_along_line(geom, spacing_m)
        point_chunks.append(pts)
        counts_list.append(len(pts))

    if not point_chunks:
        empty_coords = np.empty(0, dtype=np.float64)
        empty_idx = np.empty(0, dtype=np.int64)
        return empty_coords, empty_coords, empty_idx, empty_idx

    all_pts = np.vstack(point_chunks)
    counts = np.asarray(counts_list, dtype=np.int64)
    starts = np.empty_like(counts)
    starts[0] = 0
    if counts.size > 1:
        starts[1:] = np.cumsum(counts[:-1])
    return all_pts[:, 0], all_pts[:, 1], starts, counts


def compute_edge_timeseries(
    edges_gdf: gpd.GeoDataFrame,
    ds: xr.Dataset,
    spacing_m: float,
    statistics: Sequence[str],
) -> pd.DataFrame:
    """Compute time-major per-edge flood depth and speed statistics.

    Args:
        edges_gdf: Road edges GeoDataFrame with 'edge_id', 'is_bridge', and CRS.
        ds: Validated flood dataset with dims (time, y, x) and global 'crs' attr.
        spacing_m: Maximum sampling spacing along each edge in metres.
        statistics: Names of reduction statistics registered in STATISTICS.

    Returns:
        Long-format, time-major DataFrame with columns edge_id, time_s,
        depth_{stat}, speed_{stat} for each requested statistic, n_points,
        and is_bridge.
    """
    flood_crs = ds.attrs.get("crs")
    if edges_gdf.crs is None or not flood_crs or not edges_gdf.crs.equals(flood_crs):
        raise ValueError(
            f"CRS mismatch between edges ({edges_gdf.crs}) and flood dataset ({flood_crs})."
        )

    unknown = [name for name in statistics if name not in STATISTICS]
    if unknown:
        raise ValueError(
            f"Unknown statistic(s) {unknown}. Available: {sorted(STATISTICS)}"
        )

    px, py, starts, counts = build_edge_points(edges_gdf, spacing_m)
    depth_pts, speed_pts = sample_flood(ds, px, py)

    times = np.asarray(ds.coords["time"].values, dtype=np.float64)
    n_time = times.size
    n_edges = len(edges_gdf)

    data: dict[str, np.ndarray] = {
        "edge_id": np.tile(edges_gdf["edge_id"].to_numpy(), n_time),
        "time_s": np.repeat(times, n_edges),
    }

    for stat in statistics:
        reducer = STATISTICS[stat]
        data[f"depth_{stat}"] = reducer(depth_pts, starts, counts).ravel()
        data[f"speed_{stat}"] = reducer(speed_pts, starts, counts).ravel()

    data["n_points"] = np.tile(counts, n_time)
    data["is_bridge"] = np.tile(edges_gdf["is_bridge"].to_numpy(dtype=bool), n_time)
    return pd.DataFrame(data)
