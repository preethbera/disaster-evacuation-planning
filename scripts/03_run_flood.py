from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

import numpy as np
import xarray as xr

from evac.flood.schema import save_flood
from evac.flood.synthetic import generate_synthetic_flood, grid_from_dem
from evac.utils.config import load_config

LOGGER = logging.getLogger(__name__)


def run_synthetic(study_cfg: dict[str, Any], flood_cfg: dict[str, Any]) -> xr.Dataset:
    """Generate the synthetic flood test-fixture dataset from study and flood configs.

    Args:
        study_cfg: Parsed study-area configuration dictionary.
        flood_cfg: Parsed flood configuration dictionary.

    Returns:
        Synthetic flood xarray Dataset with dims (time, y, x).
    """
    syn_cfg = flood_cfg["synthetic"]
    x, y = grid_from_dem(study_cfg["paths"]["dem"], float(syn_cfg["resolution_m"]))
    duration_s = float(syn_cfg["duration_s"])
    interval_s = float(syn_cfg["output_interval_s"])
    times_s = np.arange(0.0, duration_s + 1e-9, interval_s, dtype=np.float64)
    breach_xy = (float(study_cfg["breach"]["x"]), float(study_cfg["breach"]["y"]))
    return generate_synthetic_flood(
        x=x,
        y=y,
        times_s=times_s,
        breach_xy=breach_xy,
        params=syn_cfg,
        crs=str(study_cfg["crs"]),
    )


RUNNERS: dict[str, Callable[[dict[str, Any], dict[str, Any]], xr.Dataset]] = {
    "synthetic": run_synthetic,
}


def main() -> None:
    """Run the selected flood generator/model and save the NetCDF output."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    study_cfg = load_config(Path("configs/study_area.yaml"))
    flood_cfg = load_config(Path("configs/flood.yaml"))

    model = flood_cfg.get("model")
    if model not in RUNNERS:
        available = ", ".join(sorted(RUNNERS))
        raise ValueError(f"Unknown flood model '{model}'. Available models: {available}")

    ds = RUNNERS[model](study_cfg, flood_cfg)
    ds.attrs["breach_time_jst"] = str(study_cfg["event"]["breach_time_jst"])

    out_path = Path(study_cfg["paths"]["flood"])
    save_flood(ds, out_path)

    depth = ds["depth"].values
    speed = np.hypot(ds["u"].values, ds["v"].values)
    file_size_mb = out_path.stat().st_size / (1024 * 1024)
    LOGGER.info(
        "Saved flood file %s (%.2f MB) | grid=%dx%d (y, x) | times=%d | "
        "depth=[%.4f, %.4f] m | speed=[%.4f, %.4f] m/s",
        out_path,
        file_size_mb,
        ds.sizes["y"],
        ds.sizes["x"],
        ds.sizes["time"],
        float(depth.min()),
        float(depth.max()),
        float(speed.min()),
        float(speed.max()),
    )


if __name__ == "__main__":
    main()
