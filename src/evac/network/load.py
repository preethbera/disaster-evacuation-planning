from __future__ import annotations

from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd


def _to_bool(value: Any) -> bool:
    """Convert a scalar attribute value to bool."""
    if pd.isna(value):
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes"}


def load_edges(gpkg_path: str | Path) -> gpd.GeoDataFrame:
    """Load the 'edges' layer from a GeoPackage and standardize edge_id and is_bridge.

    Args:
        gpkg_path: Path to the road network GeoPackage file.

    Returns:
        GeoDataFrame of road edges with string 'edge_id', bool 'is_bridge',
        geometry, and CRS preserved.
    """
    gdf = gpd.read_file(Path(gpkg_path), layer="edges")

    missing = [col for col in ("u", "v", "key") if col not in gdf.columns]
    if missing:
        raise ValueError(
            f"Missing required column(s) {missing}. Existing columns: {list(gdf.columns)}"
        )

    if "is_bridge" not in gdf.columns:
        raise ValueError(
            f"Missing required column 'is_bridge'. Existing columns: {list(gdf.columns)}"
        )

    gdf["edge_id"] = (
        gdf["u"].astype(str) + "-" + gdf["v"].astype(str) + "-" + gdf["key"].astype(str)
    )
    if pd.api.types.is_bool_dtype(gdf["is_bridge"]):
        gdf["is_bridge"] = gdf["is_bridge"].astype(bool)
    elif pd.api.types.is_numeric_dtype(gdf["is_bridge"]):
        gdf["is_bridge"] = gdf["is_bridge"].fillna(0).astype(bool)
    else:
        gdf["is_bridge"] = gdf["is_bridge"].map(_to_bool).astype(bool)

    return gdf
