"""Run a configured flood model or test fixture and save flood.nc.

Usage:
    python scripts/01_run_flood.py --config configs/flood/synthetic.yaml
"""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import xarray as xr

import evac.flood.anuga_runner
import evac.flood.synthetic
from evac.flood.schema import save_flood
from evac.utils.config import load_config
from evac.utils.paths import flood_path

LOGGER = logging.getLogger(__name__)

RUNNERS: dict[str, Callable[[dict[str, Any], dict[str, Any]], xr.Dataset]] = {
    "synthetic": evac.flood.synthetic.run,
    "anuga": evac.flood.anuga_runner.run,
}


def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Run a configured flood source.")
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to flood run configuration YAML (for example, configs/flood/synthetic.yaml).",
    )
    return parser.parse_args()


def main() -> None:
    """Run the selected flood generator/model and save the NetCDF output."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args()
    study_cfg = load_config(Path("configs/study_area.yaml"))
    flood_cfg = load_config(args.config)

    model = flood_cfg.get("model")
    if model not in RUNNERS:
        available = ", ".join(sorted(RUNNERS))
        raise ValueError(f"Unknown flood model '{model}'. Available models: {available}")

    run_name = str(flood_cfg["run"])
    ds = RUNNERS[model](study_cfg, flood_cfg)

    out_path = flood_path(study_cfg, run_name)
    save_flood(ds, out_path)

    depth = ds["depth"].values
    speed = np.hypot(ds["u"].values, ds["v"].values)
    file_size_mb = out_path.stat().st_size / (1024 * 1024)
    LOGGER.info(
        "Saved flood file %s (%.2f MB) | run=%s | grid=%dx%d (y, x) | times=%d | "
        "depth=[%.4f, %.4f] m | speed=[%.4f, %.4f] m/s",
        out_path,
        file_size_mb,
        run_name,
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
