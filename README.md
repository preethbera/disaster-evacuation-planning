# Risk-Aware Transportation Network Planning & Evacuation

## Project Overview

This research project develops a computational workflow to identify safe and quickly reachable evacuation routes during an ongoing flood. Rather than relying on static pre-disaster plans, the framework models how flood conditions evolve over time and affect road usability across a transportation network.

The project is an evolving research effort developed incrementally in collaboration with and with feedback from the supervising professor. Planned components and methodology will be refined as experiments and evaluations progress.

## Current Status

The Part 1 pipeline is built and verified on a synthetic test flood. Running the real hydrodynamic flood simulation (ANUGA) is next. Risk and passability formulation, routing, and data assimilation methods are not yet decided.

## Research Objective

The objective is to evaluate road conditions under changing flood depth and flow velocity and to support time-dependent evacuation route planning. By coupling hydrodynamic flood outputs with road network representations, the workflow aims to capture how road passability changes as floodwater spreads and to provide routes that remain viable at the time a vehicle reaches each road segment.

## Methodology

The intended end-to-end methodology connects terrain processing, road network extraction, hydrodynamic modeling, flood-to-road mapping, risk assessment, routing, data assimilation, and evaluation:

1. **Terrain preparation:** Process elevation data into a hydrologically usable digital elevation model (DEM) in a common projected coordinate reference system.
2. **Road network extraction and processing:** Extract the drivable road network from OpenStreetMap, clean topology, project geometries, and assign persistent edge identifiers and structural attributes such as bridge flags.
3. **Hydrodynamic flood simulation:** Run an existing hydrodynamic model over the study terrain to produce time-varying water depth and flow velocity fields.
4. **Mapping flood conditions to road segments:** Sample flood depth and flow velocity along each road segment at each simulation time step to build a road-level time series.
5. **Road risk and vehicle passability assessment (planned):** Translate road-segment depth and velocity conditions into time-dependent vehicle passability and risk measures.
6. **Time-dependent evacuation routing (planned):** Compute evacuation routes using time-dependent road conditions evaluated at expected vehicle arrival times.
7. **Data assimilation and updating (planned):** Incorporate available observations to update flood or road state estimates during an ongoing event, if included in the final methodology.
8. **Evaluation and validation (planned):** Inspect intermediate outputs and validate simulated flood behavior and routing outcomes against reference observations.

Each stage produces standardized file outputs consumed by downstream stages, allowing individual components to be developed, replaced, and executed independently.

## Study Area

The case study examines the 2015 Kinugawa flood in Joso City, Ibaraki, Japan. The levee breach occurred on 10 September 2015. Additional technical details, coordinates, and modeling assumptions are documented in `docs/decisions.md`.

## Data

The workflow operates on four primary datasets prepared by `notebooks/00_prepare_terrain_and_network.ipynb` and the Part 1 pipeline scripts:

- **Terrain:** Geospatial Information Authority of Japan (GSI) Digital Elevation Model, prepared at `data/interim/joso_dem_10m_utm54n_filled.tif` (unfilled backup at `data/interim/joso_dem_10m_utm54n.tif`).
- **Road network:** OpenStreetMap drivable road network, stored as GraphML at `data/processed/network/joso_roads_utm54n_clean.graphml` alongside a GeoPackage copy (`data/processed/network/joso_roads_utm54n_clean.gpkg`).
- **Flood data:** Time-varying water depth and flow velocity outputs per run at `data/processed/flood/<run>/flood.nc`.
- **Road-level data:** Per-edge flood depth and flow speed timeseries per run at `data/processed/edge_timeseries/<run>/edge_timeseries.parquet`.

Base dataset paths and directories are configured in `configs/study_area.yaml`.

## Pipeline (Part 1)

Pipeline stages communicate exclusively through files in `data/` and `outputs/`.

| Stage | Script | Input | Output | Where it runs | Status |
| --- | --- | --- | --- | --- | --- |
| 00 | `notebooks/00_prepare_terrain_and_network.ipynb` (one-off) | GSI DEM tiles, OpenStreetMap | Filled 10 m DEM (`GeoTIFF`), road graph (`GraphML`, `GeoPackage`) | Kaggle | Done |
| 01 | `scripts/01_run_flood.py` | `configs/study_area.yaml`, `configs/flood/<model>.yaml`, filled DEM | `data/processed/flood/<run>/flood.nc` | PC (synthetic) / Kaggle (ANUGA) | Synthetic test fixture done; ANUGA code written, untested |
| 02 | `scripts/02_map_to_edges.py` | Road graph (`GeoPackage`), `flood.nc`, `configs/mapping.yaml` | `data/processed/edge_timeseries/<run>/edge_timeseries.parquet` | PC | Done |
| 03 | `scripts/03_inspect_edges.py` | Road graph, `flood.nc`, edge timeseries, `configs/inspection.yaml` | `outputs/figures/<run>/` (`edges_t*s.png`, `edge_timeseries.png`) | PC | Done |

## Runs

Every flood source is identified by a named run (for example, `synthetic` or `anuga_v1`). One configuration file per flood model lives in `configs/flood/`, and outputs for each run are stored under dedicated folders:

- `data/processed/flood/<run>/flood.nc`
- `data/processed/edge_timeseries/<run>/edge_timeseries.parquet`
- `outputs/figures/<run>/`

The `synthetic` run is a test fixture for verifying the pipeline, not a physical flood simulation.

## How to Run

Create the Conda environment and install the package in editable mode:

```bash
conda env create -f environment.yml
conda activate evac
pip install -e . --no-deps
```

Run the Part 1 pipeline on the synthetic test fixture from the project root:

```bash
python scripts/01_run_flood.py --config configs/flood/synthetic.yaml
python scripts/02_map_to_edges.py --run synthetic
python scripts/03_inspect_edges.py --run synthetic
```

## Repository Layout

```text
├── configs/
│   ├── flood/
│   │   ├── anuga_smoke.yaml
│   │   ├── anuga_test.yaml
│   │   ├── anuga_v1.yaml
│   │   └── synthetic.yaml
│   ├── inspection.yaml
│   ├── mapping.yaml
│   └── study_area.yaml
├── data/
│   ├── interim/
│   ├── processed/
│   └── raw/
├── docs/
│   ├── conventions.md
│   ├── decisions.md
│   ├── flood_format.md
│   └── running_on_kaggle.md
├── notebooks/
│   └── 00_prepare_terrain_and_network.ipynb
├── outputs/
│   ├── figures/
│   └── results/
├── scripts/
│   ├── 01_run_flood.py
│   ├── 02_map_to_edges.py
│   ├── 03_inspect_edges.py
│   └── 04_make_study_area_map.py
├── src/
│   └── evac/
│       ├── assimilation/
│       ├── evaluation/
│       ├── flood/
│       │   ├── anuga_export.py
│       │   ├── anuga_runner.py
│       │   ├── grid.py
│       │   ├── schema.py
│       │   └── synthetic.py
│       ├── mapping/
│       │   ├── edges.py
│       │   └── sampling.py
│       ├── network/
│       │   └── load.py
│       ├── risk/
│       ├── routing/
│       └── utils/
│           ├── config.py
│           ├── paths.py
│           └── plotting.py
└── tests/
```

- `configs/`: Study-area, flood model, mapping, and inspection configuration files.
- `data/`: Input, intermediate, and processed datasets (including per-run flood and edge tables).
- `src/evac/network/`: Road network loading and processing.
- `src/evac/flood/`: Flood schema validation, grid generation, and model/fixture runners.
- `src/evac/mapping/`: Mapping flood conditions to road segments.
- `src/evac/risk/`: Road risk and vehicle passability assessment (planned).
- `src/evac/routing/`: Evacuation routing (planned).
- `src/evac/assimilation/`: Data assimilation (planned).
- `src/evac/evaluation/`: Evaluation and validation (planned).
- `src/evac/utils/`: Config loading, per-run path resolution, and plotting utilities.
- `scripts/`: Runnable stage scripts (`01`–`04`).
- `notebooks/`: Exploratory analysis and one-off Kaggle preparation (`00`).
- `outputs/figures/`: Generated per-run inspection figures and maps.
- `outputs/results/`: Analysis results.
- `tests/`: Tests, when introduced.
- `docs/`: Project documentation.

## Computing Environment

- **PC (Windows, conda-forge):** Codebase development, data processing, flood-to-road mapping, inspection, and downstream analysis.
- **Kaggle:** Computationally intensive hydrodynamic flood simulation with ANUGA and one-off terrain and network preparation.

## Documentation

- `docs/conventions.md`: Coding and project conventions.
- `docs/decisions.md`: Technical decisions, assumptions, limitations, and open research questions.
- `docs/flood_format.md`: Flood data format and interface.
- `docs/running_on_kaggle.md`: Instructions for running ANUGA on Kaggle.
