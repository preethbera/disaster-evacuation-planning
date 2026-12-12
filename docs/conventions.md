# Conventions

## Working Rules

- Do only what the prompt requests.
- Do not introduce unrequested features, files, configurations, documentation, or dependencies.
- Do not make independent design decisions. If something is ambiguous, choose the simplest reasonable option, make it configurable where appropriate, and document the assumption in the summary.
- Ask before adding dependencies. Prefer plain Python and the standard library over writing all the code yourself credible alternatives are available.
- Do not write tests unless explicitly requested.
- Do not read, move, modify, or delete anything inside `data/` unless explicitly instructed.
- Do not edit dependency or tooling configuration files unless explicitly instructed.
- Do not run code, scripts or terminal commands, do not create virtual environments, and do not install packages. The user runs everything in their own conda environment.

## Code Rules

- Use small, single-purpose functions.
- Include type hints and short docstrings describing inputs, outputs, and units where relevant.
- Keep code readable and straightforward.
- Avoid unnecessary abstractions, clever implementations, and dead code.
- Use `pathlib` for filesystem paths.
- Use logging instead of `print()` for application messages.
- Avoid hard-coded paths, parameters, thresholds, and coordinates. Define them in configuration files or pass them as function arguments. But please add everything in appropriate files and structure rather than dumping everything in single file.

## Project Structure

- Reusable logic belongs in `src/evac/<subpackage>/`.
- Scripts in `scripts/` should load configurations, call functions from `src/`, and save outputs.
- Notebooks should primarily call reusable functions from `src/`.
- Scripts are numbered by pipeline stage: 00 is the one-off notebook (terrain and network preparation), scripts start at 01. Each stage can be run alone.
- Each flood source is a named run (e.g. synthetic, anuga_v1). Outputs are stored under `data/processed/flood/<run>/`, `data/processed/edge_timeseries/<run>/` and `outputs/figures/<run>/`. Never save outputs to unnamed locations.
- One config file per flood model in `configs/flood/`. Model-specific code lives in its own module in `src/evac/flood/` (e.g. `synthetic.py`, later `anuga_runner.py`). Shared code stays in `schema.py` and `grid.py`. Scripts contain no model logic.
- Stages communicate through files in `data/` and `outputs/`, using documented formats.
- Before creating a file, check whether an existing module is an appropriate location.
- Do not create catch-all modules such as `misc`, `helpers`, or `utils2`.
- Create new files or directories only when necessary and explain their purpose.

## Data and Units

- Use metres for distance and elevation.
- Use seconds for time.
- Use metres per second (m/s) for velocity.
- Perform spatial operations in a single projected CRS defined in `configs/study_area.yaml`. The current CRS is EPSG:32654.
- Every spatial dataset must specify its CRS.
- Flood simulation time is measured in seconds since the levee breach.
