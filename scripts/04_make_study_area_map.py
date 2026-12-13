"""Generate the study-area map showing roads, waterways, model domain, and breach.

Usage:
    python scripts/04_make_study_area_map.py
"""

from __future__ import annotations

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from evac.network.load import load_edges, load_waterways
from evac.utils.config import load_config
from evac.utils.paths import figures_dir
from evac.utils.plotting import plot_study_area

LOGGER = logging.getLogger(__name__)


def main() -> None:
    """Load study-area layers, plot the map, and save it to outputs/figures."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    study_cfg = load_config(Path("configs/study_area.yaml"))
    anuga_cfg = load_config(Path("configs/flood/anuga_v1.yaml"))

    crs = str(study_cfg["crs"])
    edges_gdf = load_edges(study_cfg["paths"]["network_gpkg"])
    rivers_gdf = load_waterways(study_cfg["bbox_lonlat"], crs)
    breach_xy = (float(study_cfg["breach"]["x"]), float(study_cfg["breach"]["y"]))

    fig, ax = plt.subplots(figsize=(8, 10))
    plot_study_area(
        edges_gdf=edges_gdf,
        rivers_gdf=rivers_gdf,
        domain_bounds=anuga_cfg["domain"],
        breach_xy=breach_xy,
        ax=ax,
    )

    out_path = figures_dir(study_cfg, "study_area") / "study_area_map.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    LOGGER.info(
        "Saved study-area map to %s (edges=%d, waterway_features=%d)",
        out_path,
        len(edges_gdf),
        len(rivers_gdf),
    )


if __name__ == "__main__":
    main()
