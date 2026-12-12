from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any


def flood_path(study_cfg: Mapping[str, Any], run: str) -> Path:
    """Return the NetCDF flood output path for a named run.

    Args:
        study_cfg: Study-area configuration mapping containing 'paths.flood_dir'.
        run: Name of the flood run (for example, 'synthetic').

    Returns:
        Path to <flood_dir>/<run>/flood.nc relative to the project root.
    """
    return Path(study_cfg["paths"]["flood_dir"]) / run / "flood.nc"


def edge_table_path(study_cfg: Mapping[str, Any], run: str) -> Path:
    """Return the edge-timeseries Parquet path for a named run.

    Args:
        study_cfg: Study-area configuration mapping containing 'paths.edge_timeseries_dir'.
        run: Name of the flood run (for example, 'synthetic').

    Returns:
        Path to <edge_timeseries_dir>/<run>/edge_timeseries.parquet relative to the project root.
    """
    return Path(study_cfg["paths"]["edge_timeseries_dir"]) / run / "edge_timeseries.parquet"


def figures_dir(study_cfg: Mapping[str, Any], run: str) -> Path:
    """Return the inspection figures directory path for a named run.

    Args:
        study_cfg: Study-area configuration mapping containing 'paths.figures_dir'.
        run: Name of the flood run (for example, 'synthetic').

    Returns:
        Path to <figures_dir>/<run> relative to the project root.
    """
    return Path(study_cfg["paths"]["figures_dir"]) / run


def anuga_dir(study_cfg: Mapping[str, Any], run: str) -> Path:
    """Return the ANUGA working directory path for a named run.

    Args:
        study_cfg: Study-area configuration mapping containing 'paths.interim_dir'.
        run: Name of the flood run (for example, 'anuga_test').

    Returns:
        Path to <interim_dir>/anuga/<run> relative to the project root.
    """
    return Path(study_cfg["paths"]["interim_dir"]) / "anuga" / run
