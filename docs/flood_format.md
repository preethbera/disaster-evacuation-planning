# Flood Data Format

## File Format

- NetCDF file opened using `xarray`.
- Dataset dimensions, in order: `(time, y, x)`.

Flood files are stored per run at `data/processed/flood/<run>/flood.nc`, and the global `model` attribute identifies the source.

## Variables

- `depth`: Water depth in metres (`>= 0`).
- `u`: Flow velocity component in the x direction, in m/s.
- `v`: Flow velocity component in the y direction, in m/s.
- No `NaN` values are allowed.
- Dry cells must have `depth = 0`, `u = 0`, and `v = 0`.
- `float32` is the recommended data type.

## Coordinates

- `x` and `y` represent cell-centre coordinates in the projected CRS (metres).
- Both `x` and `y` must be strictly increasing.
- `y` runs from south to north.
- `time` represents seconds since the levee breach, with `t = 0` at the breach.

## Global Attributes

- Required: `crs` (for example, `"EPSG:32654"`).
- Required: `model` (for example, `"anuga"` or `"synthetic"`).
- Optional: `breach_time_jst`.

## Derived Values

- Flow speed is not stored separately.
- Calculate flow speed in m/s as `sqrt(u² + v²)`.

## Compatibility

- Every flood model and synthetic data generator must produce this format.
- Later pipeline stages must depend on this common format rather than a particular flood model.
