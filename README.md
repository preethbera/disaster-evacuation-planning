# Risk-Aware Transportation Network Planning & Evacuation

## Project Overview

This research project develops a computational workflow to identify safe and quickly reachable evacuation routes during an ongoing flood. Rather than relying on static pre-disaster plans, the framework models how flood conditions evolve over time and affect road usability across a transportation network.

The project is an evolving research effort developed incrementally in collaboration with and with feedback from the supervising professor. Planned components and methodology will be refined as experiments and evaluations progress.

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

## Data and Processing

The workflow operates on four primary datasets:

- **Terrain:** Geospatial Information Authority of Japan (GSI) Digital Elevation Model, prepared at `data/interim/joso_dem_10m_utm54n_filled.tif`.
- **Road network:** OpenStreetMap drivable road network, stored as GraphML at `data/processed/network/joso_roads_utm54n_clean.graphml` alongside a GeoPackage copy (`data/processed/network/joso_roads_utm54n_clean.gpkg`).
- **Flood data:** Time-varying water depth and flow velocity outputs from an existing hydrodynamic model (or a synthetic flood dataset during initial development), stored in a standardized NetCDF format.
- **Road-level data:** Flood depth and flow speed associated with each road segment over time.

Dataset and study-area paths are configured in `configs/study_area.yaml`.

## Project Workflow

Pipeline stages communicate exclusively through files in `data/` and `outputs/`.

| Step | Description | Input | Output | Execution Environment |
| --- | --- | --- | --- | --- |
| 1. Terrain preparation | Mosaic, reproject, resample, and fill GSI DEM tiles (completed, one-off) | GSI DEM tiles | Filled 10 m DEM (GeoTIFF) | Kaggle |
| 2. Road network preparation | Extract and clean OpenStreetMap road graph with edge geometry and IDs (completed) | OpenStreetMap | Road graph (GraphML and GeoPackage) | Kaggle |
| 3. Flood simulation | Simulate flood depth and velocity from DEM and breach inflow (planned; synthetic flood file used initially) | Filled DEM, breach inflow | `flood.nc` (depth, velocity components, spatial and temporal coordinates) | Kaggle (ANUGA) |
| 4. Flood-to-road mapping | Map flood depth and flow speed onto every road segment over time (planned) | Road graph, `flood.nc` | Road-segment time series table | PC |
| 5. Inspection | Generate diagnostic maps and plots for verification and analysis (planned) | Road-level results | Figures and plots | PC |
| 6. Risk and passability assessment | Evaluate road conditions for vehicles under changing flood conditions (planned) | Road-level flood conditions | Road risk and passability assessment | TBD |
| 7. Evacuation routing | Determine suitable evacuation routes using time-dependent road conditions (planned) | Road network and time-dependent road conditions | Evacuation routes | TBD |
| 8. Data assimilation and evaluation | Incorporate observations and evaluate the methodology (planned) | Observations and model outputs | Updated states and evaluation results | TBD |

## Repository Structure

- `configs/`: Project and study-area configuration.
- `data/raw/`: Original input data.
- `data/interim/`: Intermediate processed data.
- `data/processed/`: Prepared datasets and model outputs.
- `src/evac/network/`: Road network processing.
- `src/evac/flood/`: Flood data handling and simulation interfaces.
- `src/evac/mapping/`: Mapping flood conditions to road segments.
- `src/evac/risk/`: Road risk and vehicle passability assessment (planned).
- `src/evac/routing/`: Evacuation routing (planned).
- `src/evac/assimilation/`: Data assimilation (planned).
- `src/evac/evaluation/`: Evaluation and validation (planned).
- `src/evac/utils/`: Shared utilities.
- `scripts/`: Executable pipeline scripts.
- `notebooks/`: Exploratory analysis and one-off processing.
- `outputs/figures/`: Generated figures and maps.
- `outputs/results/`: Analysis results.
- `tests/`: Tests, when introduced.
- `docs/`: Project documentation.

## Computing Environment

The project uses two computing environments:

- **PC (Windows, conda-forge):** Used for codebase development, data processing, flood-to-road mapping, inspection, risk modeling, routing, and evaluation.
- **Kaggle:** Used for computationally intensive hydrodynamic flood simulation with ANUGA, as well as one-off terrain and network preparation tasks.

## Documentation

- `docs/conventions.md`: Coding and project conventions.
- `docs/decisions.md`: Technical decisions, assumptions, limitations, and open research questions.
- `docs/flood_format.md`: Flood data format and interface.
