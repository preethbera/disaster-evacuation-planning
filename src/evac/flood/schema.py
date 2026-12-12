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


def assemble_flood_dataset(
    x: np.ndarray,
    y: np.ndarray,
    times_s: np.ndarray,
    depth: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    crs: str,
    model: str,
    breach_time_jst: str | None = None,
) -> xr.Dataset:
    """Assemble flood arrays into an xarray Dataset matching docs/flood_format.md.

    Args:
        x: 1D x cell-centre coordinates in metres.
        y: 1D y cell-centre coordinates in metres.
        times_s: 1D time coordinates in seconds since breach.
        depth: 3D water depth array in metres, shape (time, y, x).
        u: 3D x-velocity array in m/s, shape (time, y, x).
        v: 3D y-velocity array in m/s, shape (time, y, x).
        crs: Projected CRS string (for example, 'EPSG:32654').
        model: Flood source identifier (for example, 'synthetic' or 'anuga').
        breach_time_jst: Optional breach timestamp string in JST.

    Returns:
        xarray Dataset with float32 depth, u, v and required global attributes.
    """
    attrs: dict[str, str] = {"crs": crs, "model": model}
    if breach_time_jst is not None:
        attrs["breach_time_jst"] = breach_time_jst

    return xr.Dataset(
        data_vars={
            "depth": (("time", "y", "x"), depth.astype(np.float32), {"units": "m"}),
            "u": (("time", "y", "x"), u.astype(np.float32), {"units": "m/s"}),
            "v": (("time", "y", "x"), v.astype(np.float32), {"units": "m/s"}),
        },
        coords={
            "time": ("time", times_s.astype(np.float64), {"units": "s"}),
            "y": ("y", y.astype(np.float64), {"units": "m"}),
            "x": ("x", x.astype(np.float64), {"units": "m"}),
        },
        attrs=attrs,
    )
