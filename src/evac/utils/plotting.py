from __future__ import annotations

from collections.abc import Mapping, Sequence

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.axes import Axes
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle


def _units_for_name(name: str) -> str:
    """Return physical units string for a flood or edge variable name."""
    if "depth" in name:
        return "m"
    if "speed" in name or name in {"u", "v"}:
        return "m/s"
    return ""


def nearest_time(times: np.ndarray | Sequence[float], t: float) -> float:
    """Return the available time value in seconds closest to target time t.

    Args:
        times: 1D sequence or array of available simulation times in seconds.
        t: Target time in seconds.

    Returns:
        Closest available time in seconds.
    """
    times_arr = np.asarray(times, dtype=np.float64)
    if times_arr.size == 0:
        raise ValueError("times must not be empty.")
    idx = int(np.argmin(np.abs(times_arr - float(t))))
    return float(times_arr[idx])


def plot_flood_field(
    ds: xr.Dataset,
    variable: str = "depth",
    time_s: float = 0.0,
    ax: Axes | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
) -> Axes:
    """Plot a 2D flood grid variable at the nearest available time step.

    Args:
        ds: Validated flood dataset with dims (time, y, x) and coordinates in metres.
        variable: Grid variable name ('depth', 'u', 'v', or derived 'speed').
        time_s: Target time in seconds since breach.
        ax: Optional matplotlib Axes to draw on.
        vmin: Optional lower colour limit.
        vmax: Optional upper colour limit.

    Returns:
        Matplotlib Axes containing the flood grid map and colourbar.
    """
    if ax is None:
        _, ax = plt.subplots()

    t_sel = nearest_time(ds.coords["time"].values, time_s)
    if variable == "speed" and "speed" not in ds.data_vars:
        u_slice = ds["u"].sel(time=t_sel).values
        v_slice = ds["v"].sel(time=t_sel).values
        data = np.hypot(u_slice, v_slice)
    else:
        data = ds[variable].sel(time=t_sel).values

    x = ds.coords["x"].values
    y = ds.coords["y"].values
    mesh = ax.pcolormesh(x, y, data, shading="auto", cmap="viridis", vmin=vmin, vmax=vmax)

    units = _units_for_name(variable)
    label = f"{variable} ({units})" if units else variable
    ax.figure.colorbar(mesh, ax=ax, label=label)
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_title(f"{variable} at t = {t_sel:.0f} s")
    return ax


def plot_network_variable(
    edges_gdf: gpd.GeoDataFrame,
    table: pd.DataFrame,
    column: str,
    time_s: float,
    ax: Axes | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
) -> Axes:
    """Plot road edges coloured by an edge-table variable at the nearest time.

    Higher values are drawn last so inundated segments remain visible on top.

    Args:
        edges_gdf: Road edges GeoDataFrame with 'edge_id' and line geometry.
        table: Long-format edge timeseries DataFrame with 'edge_id' and 'time_s'.
        column: Column name in table to plot (for example, 'depth_max' or 'speed_max').
        time_s: Target time in seconds since breach.
        ax: Optional matplotlib Axes to draw on.
        vmin: Optional lower colour limit (use matching flood limits when available).
        vmax: Optional upper colour limit (use matching flood limits when available).

    Returns:
        Matplotlib Axes containing the coloured road network and colourbar.
    """
    if ax is None:
        _, ax = plt.subplots()

    t_sel = nearest_time(table["time_s"].unique(), time_s)
    sub = table.loc[table["time_s"] == t_sel, ["edge_id", column]]
    merged = edges_gdf[["edge_id", "geometry"]].merge(sub, on="edge_id", how="left")
    merged = merged.sort_values(column, ascending=True, na_position="first")

    units = _units_for_name(column)
    label = f"{column} ({units})" if units else column
    merged.plot(
        column=column,
        ax=ax,
        cmap="viridis",
        vmin=vmin,
        vmax=vmax,
        linewidth=1.2,
        legend=True,
        legend_kwds={"label": label},
    )
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_title(f"{column} at t = {t_sel:.0f} s")
    return ax


def plot_edge_timeseries(
    table: pd.DataFrame,
    edge_ids: Sequence[str],
    columns: Sequence[str],
    ax: Axes | None = None,
) -> Axes:
    """Plot timeseries lines over time for selected road edges and columns.

    Args:
        table: Long-format edge timeseries DataFrame with 'edge_id' and 'time_s'.
        edge_ids: Selected edge_id strings to plot.
        columns: Column names in table to plot over time.
        ax: Optional matplotlib Axes to draw on.

    Returns:
        Matplotlib Axes containing the timeseries lines.
    """
    if ax is None:
        _, ax = plt.subplots()

    sub = table[table["edge_id"].isin(edge_ids)].sort_values("time_s")
    linestyles = ["-", "--", "-.", ":"]
    prop_cycle = plt.rcParams["axes.prop_cycle"].by_key().get("color", ["C0"])

    for idx, edge_id in enumerate(edge_ids):
        edge_df = sub[sub["edge_id"] == edge_id]
        color = prop_cycle[idx % len(prop_cycle)]
        for col_idx, col in enumerate(columns):
            label = f"{edge_id} ({col})" if len(columns) > 1 else str(edge_id)
            ax.plot(
                edge_df["time_s"],
                edge_df[col],
                color=color,
                linestyle=linestyles[col_idx % len(linestyles)],
                label=label,
            )

    ax.set_xlabel("time (s)")
    if len(columns) == 1:
        col_name = columns[0]
        units = _units_for_name(col_name)
        ax.set_ylabel(f"{col_name} ({units})" if units else col_name)
    else:
        ax.set_ylabel("value (m, m/s)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize="small")
    return ax


def plot_study_area(
    edges_gdf: gpd.GeoDataFrame,
    rivers_gdf: gpd.GeoDataFrame,
    domain_bounds: Mapping[str, float] | tuple[float, float, float, float],
    breach_xy: tuple[float, float],
    ax: Axes | None = None,
) -> Axes:
    """Plot the study-area road network, waterways, model domain, and breach point.

    Args:
        edges_gdf: Road network edges GeoDataFrame in the projected CRS (metres).
        rivers_gdf: Rivers and water-bodies GeoDataFrame in the same CRS (metres).
        domain_bounds: Model domain bounds as a mapping (x_min_m, x_max_m,
            y_min_m, y_max_m) or a tuple (x_min, y_min, x_max, y_max) in metres.
        breach_xy: Breach coordinates (x, y) in metres.
        ax: Optional matplotlib Axes to draw on.

    Returns:
        Matplotlib Axes in projected metres with equal aspect and labelled axes.
    """
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 10))

    if isinstance(domain_bounds, Mapping):
        x_min = float(domain_bounds["x_min_m"])
        x_max = float(domain_bounds["x_max_m"])
        y_min = float(domain_bounds["y_min_m"])
        y_max = float(domain_bounds["y_max_m"])
    else:
        x_min, y_min, x_max, y_max = (float(v) for v in domain_bounds)

    edges_gdf.plot(ax=ax, color="#cccccc", linewidth=0.6, zorder=1)
    if not rivers_gdf.empty:
        rivers_gdf.plot(ax=ax, color="tab:blue", alpha=0.7, linewidth=1.2, zorder=2)

    domain_rect = Rectangle(
        (x_min, y_min),
        x_max - x_min,
        y_max - y_min,
        linewidth=1.5,
        edgecolor="red",
        facecolor="none",
        zorder=3,
    )
    ax.add_patch(domain_rect)

    bx, by = float(breach_xy[0]), float(breach_xy[1])
    breach_marker = ax.scatter(
        [bx],
        [by],
        color="red",
        edgecolor="black",
        s=70,
        zorder=4,
        label="Breach",
    )
    ax.annotate(
        "Breach",
        xy=(bx, by),
        xytext=(8, 8),
        textcoords="offset points",
        color="red",
        fontweight="bold",
        zorder=5,
    )

    handles = [
        Line2D([0], [0], color="#cccccc", lw=1.2, label="Roads"),
        Patch(facecolor="tab:blue", edgecolor="tab:blue", alpha=0.7, label="Rivers & water"),
        Patch(facecolor="none", edgecolor="red", lw=1.5, label="Model domain"),
        breach_marker,
    ]
    ax.legend(handles=handles, loc="upper right")
    ax.set_aspect("equal")
    ax.ticklabel_format(style="plain", useOffset=False)
    ax.set_xlabel("x (m, EPSG:32654)")
    ax.set_ylabel("y (m, EPSG:32654)")
    ax.set_title("Study Area (EPSG:32654)")
    return ax
