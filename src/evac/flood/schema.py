from __future__ import annotations

from pathlib import Path

import numpy as np
import xarray as xr


def validate_flood_dataset(ds: xr.Dataset) -> None:
    """Validate that an xarray Dataset conforms to the flood format contract.

    Args:
        ds: Flood dataset containing depth (m) and velocity components u, v (m/s)
            over dimensions (time, y, x), with spatial coordinates in metres
            and time in seconds since breach.

    Raises:
        ValueError: If required variables, dimensions, coordinate monotonicity,
            value constraints, or global attributes are violated.
    """
    required_attrs = ("crs", "model")
    for attr in required_attrs:
        if attr not in ds.attrs or not ds.attrs[attr]:
            raise ValueError(f"Missing required global attribute: '{attr}'.")

    required_vars = ("depth", "u", "v")
    for var in required_vars:
        if var not in ds.data_vars:
            raise ValueError(f"Missing required variable: '{var}'.")
        if ds[var].dims != ("time", "y", "x"):
            raise ValueError(
                f"Variable '{var}' must have dimensions ('time', 'y', 'x'), "
                f"got {ds[var].dims}."
            )
        if bool(ds[var].isnull().any()):
            raise ValueError(f"Variable '{var}' contains NaN values.")

    if bool((ds["depth"] < 0).any()):
        raise ValueError("Variable 'depth' contains negative values.")

    for coord in ("x", "y"):
        if coord not in ds.coords:
            raise ValueError(f"Missing required coordinate: '{coord}'.")
        values = np.asarray(ds.coords[coord].values)
        if values.ndim != 1 or values.size == 0:
            raise ValueError(f"Coordinate '{coord}' must be a non-empty 1D array.")
        if np.isnan(values).any():
            raise ValueError(f"Coordinate '{coord}' contains NaN values.")
        if values.size > 1 and not np.all(np.diff(values) > 0):
            raise ValueError(f"Coordinate '{coord}' must be strictly increasing.")


def load_flood(path: str | Path) -> xr.Dataset:
    """Open a NetCDF flood dataset and validate it against the flood schema.

    Args:
        path: Path to the NetCDF flood file.

    Returns:
        Validated xarray Dataset with depth (m), u (m/s), and v (m/s).
    """
    flood_path = Path(path)
    ds = xr.open_dataset(flood_path)
    try:
        validate_flood_dataset(ds)
    except Exception:
        ds.close()
        raise
    return ds


def save_flood(ds: xr.Dataset, path: str | Path) -> None:
    """Validate and write a flood dataset to a compressed NetCDF file.

    Args:
        ds: Flood dataset conforming to the flood format contract.
        path: Output NetCDF file path.
    """
    validate_flood_dataset(ds)
    flood_path = Path(path)
    flood_path.parent.mkdir(parents=True, exist_ok=True)
    encoding = {
        var: {"zlib": True, "complevel": 4}
        for var in ("depth", "u", "v")
    }
    ds.to_netcdf(flood_path, encoding=encoding)
