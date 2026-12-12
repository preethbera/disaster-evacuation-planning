"""Run the ANUGA 2D hydrodynamic flood model (requires anuga; intended for Kaggle)."""

from __future__ import annotations

import logging
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
import xarray as xr

from evac.flood import anuga_export
from evac.utils.paths import anuga_dir

LOGGER = logging.getLogger(__name__)


def read_dem(dem_path: str | Path) -> tuple[np.ndarray, float, float, float]:
    """Read band 1 of a north-up DEM raster as float32 and validate against nodata/NaN.

    Args:
        dem_path: Path to the DEM GeoTIFF file.

    Returns:
        Tuple (array, x_left, y_top, cell_size_m) where array is 2D float32
        elevation in metres, (x_left, y_top) is the top-left corner in metres,
        and cell_size_m is the square pixel size in metres.
    """
    with rasterio.open(Path(dem_path)) as src:
        arr = src.read(1).astype(np.float32)
        nodata = src.nodata
        transform = src.transform

    if np.isnan(arr).any():
        raise ValueError(f"DEM contains NaN values: {dem_path}")
    if nodata is not None and not np.isnan(nodata) and np.any(arr == np.float32(nodata)):
        raise ValueError(f"DEM contains nodata ({nodata}) values: {dem_path}")

    cell_x = float(transform.a)
    cell_y = float(-transform.e)
    if cell_x <= 0.0 or not np.isclose(cell_x, cell_y):
        raise ValueError(
            f"DEM must have square positive pixels in north-up orientation, "
            f"got cell_x={cell_x}, cell_y={cell_y}."
        )

    return arr, float(transform.c), float(transform.f), cell_x


def check_domain_inside_dem(
    domain_cfg: Mapping[str, Any],
    dem_bounds: tuple[float, float, float, float],
) -> None:
    """Validate that the configured simulation domain lies completely inside DEM bounds.

    Args:
        domain_cfg: Domain bounds mapping with x_min_m, x_max_m, y_min_m, y_max_m.
        dem_bounds: DEM bounds (left, bottom, right, top) in metres.

    Raises:
        ValueError: If any edge of the domain extends outside the DEM bounds.
    """
    dem_left, dem_bottom, dem_right, dem_top = (float(v) for v in dem_bounds)
    x_min = float(domain_cfg["x_min_m"])
    x_max = float(domain_cfg["x_max_m"])
    y_min = float(domain_cfg["y_min_m"])
    y_max = float(domain_cfg["y_max_m"])

    if (
        x_min < dem_left
        or x_max > dem_right
        or y_min < dem_bottom
        or y_max > dem_top
    ):
        raise ValueError(
            f"Domain bounds (x=[{x_min}, {x_max}], y=[{y_min}, {y_max}]) are not "
            f"fully inside DEM bounds (x=[{dem_left}, {dem_right}], "
            f"y=[{dem_bottom}, {dem_top}])."
        )


def sample_dem_nearest(
    dem: np.ndarray,
    x_left: float,
    y_top: float,
    cell_size_m: float,
    x: np.ndarray,
    y: np.ndarray,
) -> np.ndarray:
    """Perform vectorised nearest-cell DEM lookup in absolute UTM coordinates.

    Args:
        dem: 2D DEM elevation array in metres.
        x_left: Left edge x coordinate of the DEM in metres.
        y_top: Top edge y coordinate of the DEM in metres.
        cell_size_m: Square DEM cell size in metres.
        x: Query x coordinates in metres.
        y: Query y coordinates in metres.

    Returns:
        Sampled elevation values in metres matching the shape of x and y.
    """
    x_arr = np.asarray(x, dtype=np.float64)
    y_arr = np.asarray(y, dtype=np.float64)
    cell = float(cell_size_m)
    row = np.floor((float(y_top) - y_arr) / cell).astype(np.int64)
    col = np.floor((x_arr - float(x_left)) / cell).astype(np.int64)
    row = np.clip(row, 0, dem.shape[0] - 1)
    col = np.clip(col, 0, dem.shape[1] - 1)
    return dem[row, col]


def circle_polygon(
    cx: float,
    cy: float,
    radius_m: float,
    n: int = 16,
) -> list[list[float]]:
    """Build a counter-clockwise circular polygon approximation.

    Args:
        cx: Centre x coordinate in metres.
        cy: Centre y coordinate in metres.
        radius_m: Circle radius in metres.
        n: Number of polygon vertices.

    Returns:
        List of [x, y] vertex pairs ordered counter-clockwise.
    """
    if radius_m <= 0.0:
        raise ValueError(f"radius_m must be positive, got {radius_m}.")
    if n < 3:
        raise ValueError(f"n must be >= 3, got {n}.")

    angles = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    return [
        [float(cx + radius_m * np.cos(angle)), float(cy + radius_m * np.sin(angle))]
        for angle in angles
    ]


def hydrograph_discharge(
    t: float,
    times_s: Sequence[float] | np.ndarray,
    discharge_m3s: Sequence[float] | np.ndarray,
) -> float:
    """Evaluate piecewise-linear hydrograph discharge at time t in seconds.

    Values after the last entry in times_s return the final discharge value.

    Args:
        t: Time in seconds since breach.
        times_s: Monotonically increasing hydrograph time points in seconds.
        discharge_m3s: Discharge values in m^3/s corresponding to times_s.

    Returns:
        Interpolated discharge in m^3/s.
    """
    return float(
        np.interp(
            float(t),
            np.asarray(times_s, dtype=np.float64),
            np.asarray(discharge_m3s, dtype=np.float64),
        )
    )


def hydrograph_volume(
    times_s: Sequence[float] | np.ndarray,
    discharge_m3s: Sequence[float] | np.ndarray,
    t_end: float | None = None,
) -> float:
    """Compute total hydrograph volume in m^3 by trapezoidal integration.

    Args:
        times_s: Monotonically increasing time points in seconds.
        discharge_m3s: Discharge values in m^3/s.
        t_end: Optional upper integration bound in seconds.

    Returns:
        Integrated water volume in m^3.
    """
    t_arr = np.asarray(times_s, dtype=np.float64)
    q_arr = np.asarray(discharge_m3s, dtype=np.float64)
    if t_end is not None:
        t_limit = float(t_end)
        if t_limit <= t_arr[0]:
            return 0.0
        if t_limit < t_arr[-1]:
            mask = t_arr < t_limit
            q_end = hydrograph_discharge(t_limit, t_arr, q_arr)
            t_arr = np.append(t_arr[mask], t_limit)
            q_arr = np.append(q_arr[mask], q_end)

    trapezoid_fn = getattr(np, "trapezoid", None) or getattr(np, "trapz")
    return float(trapezoid_fn(q_arr, t_arr))


def build_domain(study_cfg: Mapping[str, Any], flood_cfg: Mapping[str, Any]) -> Any:
    """Create and configure the ANUGA domain in local coordinates.

    Args:
        study_cfg: Study-area configuration mapping.
        flood_cfg: ANUGA flood run configuration mapping.

    Returns:
        Configured ANUGA Domain instance with elevation, dry stage, friction,
        and reflective boundaries.
    """
    import anuga

    dem, x_left, y_top, cell_size_m = read_dem(study_cfg["paths"]["dem"])
    dem_bounds = (
        x_left,
        y_top - dem.shape[0] * cell_size_m,
        x_left + dem.shape[1] * cell_size_m,
        y_top,
    )
    domain_cfg = flood_cfg["domain"]
    check_domain_inside_dem(domain_cfg, dem_bounds)

    x0 = float(domain_cfg["x_min_m"])
    y0 = float(domain_cfg["y_min_m"])
    width = float(domain_cfg["x_max_m"]) - x0
    height = float(domain_cfg["y_max_m"]) - y0

    bounding_polygon = [[0.0, 0.0], [width, 0.0], [width, height], [0.0, height]]
    boundary_tags = {"bottom": [0], "right": [1], "top": [2], "left": [3]}

    mesh_cfg = flood_cfg["mesh"]
    bx_local = float(study_cfg["breach"]["x"]) - x0
    by_local = float(study_cfg["breach"]["y"]) - y0
    refine_poly = circle_polygon(
        bx_local,
        by_local,
        float(mesh_cfg["refine_radius_m"]),
    )

    domain = anuga.create_domain_from_regions(  # verify on Kaggle
        bounding_polygon,
        boundary_tags=boundary_tags,
        maximum_triangle_area=float(mesh_cfg["max_triangle_area_m2"]),
        interior_regions=[[refine_poly, float(mesh_cfg["refine_triangle_area_m2"])]],  # verify on Kaggle
        use_cache=False,  # verify on Kaggle
        verbose=False,  # verify on Kaggle
    )

    def _elevation(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        return sample_dem_nearest(dem, x_left, y_top, cell_size_m, x + x0, y + y0)

    domain.set_quantity("elevation", _elevation)  # verify on Kaggle
    domain.set_quantity("stage", _elevation)  # verify on Kaggle
    domain.set_quantity("friction", float(flood_cfg["friction"]["manning_n"]))  # verify on Kaggle

    reflective = anuga.Reflective_boundary(domain)  # verify on Kaggle
    domain.set_boundary(  # verify on Kaggle
        {
            "bottom": reflective,
            "right": reflective,
            "top": reflective,
            "left": reflective,
        }
    )

    LOGGER.info(
        "Built ANUGA domain with %d triangles",
        domain.number_of_triangles,  # verify on Kaggle
    )
    return domain


def add_breach_inlet(
    domain: Any,
    study_cfg: Mapping[str, Any],
    flood_cfg: Mapping[str, Any],
) -> None:
    """Attach an Inlet_operator at the breach location driven by the hydrograph.

    Args:
        domain: Configured ANUGA Domain in local coordinates.
        study_cfg: Study-area configuration mapping with breach coordinates.
        flood_cfg: ANUGA flood run configuration mapping.
    """
    import anuga

    domain_cfg = flood_cfg["domain"]
    x0 = float(domain_cfg["x_min_m"])
    y0 = float(domain_cfg["y_min_m"])
    bx_local = float(study_cfg["breach"]["x"]) - x0
    by_local = float(study_cfg["breach"]["y"]) - y0

    inflow_poly = circle_polygon(
        bx_local,
        by_local,
        float(flood_cfg["breach"]["inflow_radius_m"]),
    )

    hydro_cfg = flood_cfg["hydrograph"]
    times_s = np.asarray(hydro_cfg["times_s"], dtype=np.float64)
    discharge_m3s = np.asarray(hydro_cfg["discharge_m3s"], dtype=np.float64)

    def _inflow_q(t: float) -> float:
        return hydrograph_discharge(t, times_s, discharge_m3s)

    inlet_region = anuga.Region(domain, polygon=inflow_poly)  # verify on Kaggle
    anuga.Inlet_operator(domain, inlet_region, _inflow_q)  # verify on Kaggle

    t_final = float(flood_cfg["simulation"]["final_time_s"])
    full_volume = hydrograph_volume(times_s, discharge_m3s)
    sim_volume = hydrograph_volume(times_s, discharge_m3s, t_end=t_final)
    LOGGER.info(
        "Hydrograph volume: full=%.2e m^3 | simulated(0..%.0fs)=%.2e m^3",
        full_volume,
        t_final,
        sim_volume,
    )

    expected_min, expected_max = hydro_cfg["expected_volume_m3"]
    if full_volume < float(expected_min) or full_volume > float(expected_max):
        LOGGER.warning(
            "Full hydrograph volume %.2e m^3 is outside expected range [%.2e, %.2e] m^3",
            full_volume,
            float(expected_min),
            float(expected_max),
        )


def simulate(
    domain: Any,
    flood_cfg: Mapping[str, Any],
    out_dir: str | Path,
) -> Path:
    """Evolve the ANUGA domain and return the output .sww file path.

    Args:
        domain: Configured ANUGA Domain with boundary conditions and operators.
        flood_cfg: ANUGA flood run configuration mapping.
        out_dir: Output directory where the .sww file will be written.

    Returns:
        Path to the generated .sww NetCDF/SWW output file.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    run_name = str(flood_cfg["run"])
    domain.set_name(run_name)  # verify on Kaggle
    domain.set_datadir(str(out_path))  # verify on Kaggle

    sim_cfg = flood_cfg["simulation"]
    yieldstep = float(sim_cfg["output_interval_s"])
    finaltime = float(sim_cfg["final_time_s"])
    max_timestep_s = float(sim_cfg["max_timestep_s"])
    domain.set_evolve_max_timestep(max_timestep_s)  # verify on Kaggle

    t_start = time.perf_counter()
    for t in domain.evolve(yieldstep=yieldstep, finaltime=finaltime):  # verify on Kaggle
        LOGGER.info(
            "t=%.0f s | %s",
            float(t),
            domain.timestepping_statistics(),  # verify on Kaggle
        )
    elapsed_s = time.perf_counter() - t_start
    LOGGER.info("ANUGA simulation completed in %.2f s", elapsed_s)

    return out_path / f"{run_name}.sww"


def run(study_cfg: Mapping[str, Any], flood_cfg: Mapping[str, Any]) -> xr.Dataset:
    """Run the full ANUGA workflow and return the standardized flood Dataset.

    Args:
        study_cfg: Study-area configuration mapping.
        flood_cfg: ANUGA flood run configuration mapping.

    Returns:
        Standardized flood xarray Dataset in absolute UTM coordinates.
    """
    t_start = time.perf_counter()
    run_name = str(flood_cfg["run"])

    domain = build_domain(study_cfg, flood_cfg)
    add_breach_inlet(domain, study_cfg, flood_cfg)
    sww_path = simulate(domain, flood_cfg, anuga_dir(study_cfg, run_name))
    ds = anuga_export.to_flood_dataset(sww_path, study_cfg, flood_cfg)

    LOGGER.info(
        "Completed ANUGA run '%s' in %.2f s",
        run_name,
        time.perf_counter() - t_start,
    )
    return ds
