"""Generate inspection figures for per-edge flood depth and speed.

Usage:
    python scripts/03_inspect_edges.py --run synthetic
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evac.flood.schema import load_flood
from evac.network.load import load_edges
from evac.utils.config import load_config
from evac.utils.paths import edge_table_path, figures_dir, flood_path
from evac.utils.plotting import (
    nearest_time,
    plot_edge_timeseries,
    plot_flood_field,
    plot_network_variable,
)

LOGGER = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Inspect edge-level flood outputs.")
    parser.add_argument(
        "--run",
        required=True,
        help="Flood run name (for example, synthetic).",
    )
    return parser.parse_args()


def _matching_limits(
    ds_depth: np.ndarray,
    ds_speed: np.ndarray,
    variable: str,
) -> tuple[float | None, float | None]:
    """Return shared (vmin, vmax) colour limits matching the flood grid slice."""
    if "depth" in variable:
        return 0.0, float(ds_depth.max())
    if "speed" in variable:
        return 0.0, float(ds_speed.max())
    return None, None


def main() -> None:
    """Generate spatial and timeseries inspection figures for edge flood results."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args()
    run_name = str(args.run)

    study_cfg = load_config(Path("configs/study_area.yaml"))
    inspect_cfg = load_config(Path("configs/inspection.yaml"))

    edges_gdf = load_edges(study_cfg["paths"]["network_gpkg"])
    table = pd.read_parquet(edge_table_path(study_cfg, run_name))

    output_dir = figures_dir(study_cfg, run_name)
    output_dir.mkdir(parents=True, exist_ok=True)
    dpi = int(inspect_cfg["dpi"])
    variables = list(inspect_cfg["variables"])

    with load_flood(flood_path(study_cfg, run_name)) as ds:
        flood_times = ds.coords["time"].values
        for target_t in inspect_cfg["times_s"]:
            t_val = float(target_t)
            t_flood = nearest_time(flood_times, t_val)
            depth_slice = ds["depth"].sel(time=t_flood).values
            speed_slice = np.hypot(
                ds["u"].sel(time=t_flood).values,
                ds["v"].sel(time=t_flood).values,
            )
            depth_vmin, depth_vmax = 0.0, float(depth_slice.max())

            n_panels = 1 + len(variables)
            fig, axes = plt.subplots(1, n_panels, figsize=(6 * n_panels, 6))
            plot_flood_field(
                ds,
                variable="depth",
                time_s=t_val,
                ax=axes[0],
                vmin=depth_vmin,
                vmax=depth_vmax,
            )

            for idx, var in enumerate(variables):
                vmin, vmax = _matching_limits(depth_slice, speed_slice, var)
                plot_network_variable(
                    edges_gdf,
                    table,
                    column=var,
                    time_s=t_val,
                    ax=axes[idx + 1],
                    vmin=vmin,
                    vmax=vmax,
                )

            fig.tight_layout()
            fig_path = output_dir / f"edges_t{int(target_t)}s.png"
            fig.savefig(fig_path, dpi=dpi, bbox_inches="tight")
            plt.close(fig)
            LOGGER.info("Saved spatial inspection figure: %s", fig_path)

    n_top = int(inspect_cfg["n_timeseries_edges"])
    top_edge_ids = (
        table.groupby("edge_id")["depth_max"]
        .max()
        .nlargest(n_top)
        .index.astype(str)
        .tolist()
    )

    fig, axes = plt.subplots(
        len(variables),
        1,
        figsize=(9, 4 * len(variables)),
        sharex=True,
    )
    axes_list = [axes] if len(variables) == 1 else list(axes)
    for ax, var in zip(axes_list, variables):
        plot_edge_timeseries(table, top_edge_ids, [var], ax=ax)
    axes_list[0].set_title(f"Top {n_top} edges by peak depth_max")

    fig.tight_layout()
    ts_path = output_dir / "edge_timeseries.png"
    fig.savefig(ts_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    LOGGER.info(
        "Saved timeseries inspection figure: %s (run=%s, edges=%s)",
        ts_path,
        run_name,
        top_edge_ids,
    )


if __name__ == "__main__":
    main()
