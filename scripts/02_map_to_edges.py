"""Map flood depth and flow speed onto road edges and save the edge timeseries.

Usage:
    python scripts/02_map_to_edges.py --run synthetic
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from evac.flood.schema import load_flood
from evac.mapping.edges import compute_edge_timeseries
from evac.mapping.sampling import count_multipart
from evac.network.load import load_edges
from evac.utils.config import load_config
from evac.utils.paths import edge_table_path, flood_path

LOGGER = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Map flood fields onto road edges.")
    parser.add_argument(
        "--run",
        required=True,
        help="Flood run name (for example, synthetic).",
    )
    return parser.parse_args()


def main() -> None:
    """Map flood depth and speed onto road edges and save the edge timeseries."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args()
    run_name = str(args.run)

    study_cfg = load_config(Path("configs/study_area.yaml"))
    mapping_cfg = load_config(Path("configs/mapping.yaml"))

    edges_gdf = load_edges(study_cfg["paths"]["network_gpkg"])
    n_multipart = count_multipart(edges_gdf.geometry)

    with load_flood(flood_path(study_cfg, run_name)) as ds:
        n_time = ds.sizes["time"]
        df = compute_edge_timeseries(
            edges_gdf=edges_gdf,
            ds=ds,
            spacing_m=float(mapping_cfg["spacing_m"]),
            statistics=mapping_cfg["statistics"],
        )

    out_path = edge_table_path(study_cfg, run_name)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)

    n_edges = len(edges_gdf)
    n_rows = len(df)
    n_sample_points = int(df["n_points"].iloc[:n_edges].sum()) if n_rows > 0 else 0
    n_flooded_edges = (
        int((df.groupby("edge_id")["depth_max"].max() > 0.0).sum())
        if "depth_max" in df.columns and n_rows > 0
        else 0
    )
    max_depth = (
        float(df["depth_max"].max())
        if "depth_max" in df.columns and n_rows > 0
        else 0.0
    )
    max_speed = (
        float(df["speed_max"].max())
        if "speed_max" in df.columns and n_rows > 0
        else 0.0
    )

    LOGGER.info(
        "Saved edge timeseries to %s | run=%s | edges=%d | times=%d | rows=%d | "
        "sample_points=%d | edges_depth_max_gt_0=%d | max_depth=%.4f m | "
        "max_speed=%.4f m/s | multipart_geoms=%d",
        out_path,
        run_name,
        n_edges,
        n_time,
        n_rows,
        n_sample_points,
        n_flooded_edges,
        max_depth,
        max_speed,
        n_multipart,
    )


if __name__ == "__main__":
    main()
