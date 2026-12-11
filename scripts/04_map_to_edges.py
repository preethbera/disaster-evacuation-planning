from __future__ import annotations

import logging
from pathlib import Path

from evac.flood.schema import load_flood
from evac.mapping.edges import compute_edge_timeseries
from evac.network.load import load_edges
from evac.utils.config import load_config

LOGGER = logging.getLogger(__name__)


def main() -> None:
    """Map flood depth and speed onto road edges and save the edge timeseries."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    study_cfg = load_config(Path("configs/study_area.yaml"))
    mapping_cfg = load_config(Path("configs/mapping.yaml"))

    edges_gdf = load_edges(study_cfg["paths"]["network_gpkg"])
    n_non_linestring = int((edges_gdf.geometry.geom_type != "LineString").sum())

    with load_flood(study_cfg["paths"]["flood"]) as ds:
        n_time = ds.sizes["time"]
        df = compute_edge_timeseries(
            edges_gdf=edges_gdf,
            ds=ds,
            spacing_m=float(mapping_cfg["spacing_m"]),
            statistics=mapping_cfg["statistics"],
        )

    out_path = Path(study_cfg["paths"]["edge_timeseries"])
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
        "Saved edge timeseries to %s | edges=%d | times=%d | rows=%d | "
        "sample_points=%d | edges_depth_max_gt_0=%d | max_depth=%.4f m | "
        "max_speed=%.4f m/s | non_linestring_geoms=%d",
        out_path,
        n_edges,
        n_time,
        n_rows,
        n_sample_points,
        n_flooded_edges,
        max_depth,
        max_speed,
        n_non_linestring,
    )


if __name__ == "__main__":
    main()
