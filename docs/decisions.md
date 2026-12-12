# Technical Decisions

## Decided

- **D1. Disaster:** Floods. Reason: Initial research application, with potential for future extension.
- **D2. Research focus:** Evacuation during the disaster, not before it. Reason: Evacuation decisions must adapt as conditions evolve.
- **D3. Road condition evaluation:** Evaluate road conditions at the expected vehicle arrival time at each road segment. Reason: A road that is passable during planning may become impassable before the vehicle reaches it.
- **D4. Road network:** OpenStreetMap drivable road network extracted using OSMnx and projected to EPSG:32654. The network contains 5,591 nodes and 15,736 directed edges. Each edge has an `edge_id` constructed from `(u, v, key)` and an `is_bridge` flag. There are 333 flagged bridge edges. One edge crossing the DEM boundary was clipped to the boundary. Reason: Provides a standardized, projected drivable graph with persistent edge identifiers and bridge metadata aligned to the DEM domain.
- **D5. Flood model:** Use an existing hydrodynamic model rather than developing a new one. ANUGA is the selected model, with LISFLOOD-FP as a fallback. ANUGA 4.2.0 installs using pip on Kaggle and has successfully run a toy example. A simulation using the actual terrain has not been tested. ANUGA runs on Kaggle, not on the PC. Reason: Leverages an established 2D hydrodynamic solver on Kaggle compute rather than building a custom solver.
- **D6. Flood variables:** Water depth (m) and flow velocity components (`u`, `v` in m/s). Reason: Flood extent alone is insufficient for vehicle-specific passability assessment.
- **D7. Study case:** 2015 Kinugawa flood, Joso City, Ibaraki, Japan. The levee breach occurred at Kamisanya (Misaka-machi), on the left (east) bank, approximately 21 km upstream of the Tone River confluence, at 12:50 JST on 10 September 2015. Only this breach is modelled. Wakamiya-do overflow, reported at approximately 07:40 JST, is excluded. Reason: Focuses the initial historical case study on a single primary levee breach event.
- **D8. Breach location:** Approximate coordinates, subject to refinement: 36.0916 N, 139.9625 E, corresponding to UTM 54N coordinates (406599.27 E, 3994606.49 N). Located behind the levee crest on the east bank. Reason: Establishes an initial inflow point behind the east-bank levee crest for hydrodynamic model setup.
- **D9. Study area:** Working longitude and latitude envelope: west 139.940, south 35.985, east 140.035, north 36.145. Approximately 9 × 18 km. The domain may be cropped for the hydrodynamic simulation because its northern section is upstream of the breach. Reason: Defines the working road and terrain extent while allowing a smaller hydrodynamic simulation domain.
- **D10. Terrain:** GSI DEM5A, 5 m resolution, based on airborne laser measurements. Latest available data from six tiles: 533977, 534070, 543907, 543917, 544000, and 544010, downloaded from `service.gsi.go.jp`. Source datum JGD2024, tagged as EPSG:6668 in the processing notebook. The difference is negligible for this study. The tiles were mosaicked, reprojected to EPSG:32654, resampled to 10 m, and filled using interpolation for nodata values (-9999), mostly located in the river channel. Filling used rasterio `fillnodata` with a 100 m search distance. Final file: `data/interim/joso_dem_10m_utm54n_filled.tif`. Unfilled backup: `data/interim/joso_dem_10m_utm54n.tif`. Inspection at 140.0 E found no visible seam, with a mean elevation step of -0.06 m. Reason: Produces a continuous 10 m projected DEM free of nodata gaps for mapping and flood simulation.
- **D11. Flood-to-road mapping:** Sample points every 10 m along each road edge, always including both endpoints. Assign the nearest flood grid cell and calculate minimum, mean, and maximum depth and speed for each edge at each time step. The final statistic has not been selected. Reason: Preserves edge-level flood variation while deferring statistic selection until risk formulation.
- **D12. Time axis:** Seconds since the levee breach, with t = 0 corresponding to 10 September 2015, 12:50 JST. Reason: Provides a uniform relative time coordinate aligned to the modelled breach onset.
- **D13. Development order:** Develop and test flood-to-road mapping using a synthetic flood file before running the real hydrodynamic simulation. Done and verified: the mapping reproduced the synthetic flood pattern in the inspection figures, and row count equals edges x time steps. Reason: Decouples PC-side mapping development from Kaggle hydrodynamic simulation setup.
- **D14. Computing environment:** Windows PC with a conda-forge environment for analysis and processing. Kaggle for computationally intensive flood simulation. Reason: Separates local analysis and code development from remote compute required by ANUGA.
- **D15. Named runs and flood configs:** Each flood source is a named run (for example, `synthetic`, `anuga_v1`) with one config file per flood model in `configs/flood/`, writing outputs under `data/processed/flood/<run>/`, `data/processed/edge_timeseries/<run>/`, and `outputs/figures/<run>/`. Reason: Keeps outputs from different flood sources and test fixtures cleanly separated and reproducible.
- **D16. Stage numbering:** Stage `00` is the one-off Kaggle notebook (`notebooks/00_prepare_terrain_and_network.ipynb`), and executable pipeline scripts in `scripts/` start at `01`. Reason: Reflects the executed order of pipeline stages without renumbering existing scripts when new models are added.
- **D17. ANUGA run settings (all placeholders):** Cropped domain x 404600-413000, y 3982900-3997000; dry start; reflective boundaries; Manning n 0.035; breach inflow in a 60 m radius circle with a triangular hydrograph (0 -> 673 m3/s at 3 h -> 0 at 33 h, about 40 million m3); coarse test mesh. Run names: `anuga_test` (test), `anuga_v1` (later). Reason: Establishes a fast, bounded test configuration for verifying ANUGA simulation and `flood.nc` export on Kaggle before full-duration calibration.
  - Run `anuga_v1`: full 33 h hydrograph (118800 s), output every 600 s, same mesh and placeholders as `anuga_test`; run through a Save & Run All notebook (`docs/running_on_kaggle.md`).

## Assumptions and limitations

- The DEM represents post-event terrain from 2025-2026. The levee at Kamisanya has been rebuilt, and pre-event DEM5A/5B tiles are only partially available. The latest tiles are therefore used for consistency.
- The river channel is represented by a flat interpolated surface without bathymetry. This is considered acceptable because breach inflow is imposed rather than calculated from river flow.
- Bridges are not represented in the DEM. Bridge edges are identified using `is_bridge` and must be handled explicitly.
- Wakamiya-do overflow is excluded. One published analysis estimates that it contributed approximately one third of the floodwater in Joso. This estimate is unverified, and early inundation in the northern area may therefore be underestimated.
- The breach hydrograph will initially be a placeholder. Its total volume should fall within published estimates of approximately 34 million m³ (ALOS-2-based, NHESS 2018) to 44 million m³ (Ohtsuki and Nihei, 2017). These estimates and the reported final breach width of approximately 200 m were gathered with AI assistance and have not yet been independently verified.
- Part 1 aims to produce plausible water depth and velocity fields, not a calibrated reproduction of the historical event.
- The hydrodynamic model produces depth-averaged velocity, not the actual velocity experienced by a vehicle.
- Road-level spatial accuracy is limited by the 10 m flood grid resolution.
- The synthetic flood ignores terrain and floods the whole domain, including rivers and slopes; it is a test fixture only.
- Bridge edges currently receive flood values from the grid beneath them; they are only flagged (`is_bridge`), not handled.
- The network GeoPackage stores edges as MultiLineString; single-part ones are treated as plain lines. The 3 multi-part edges use their longest part, so sampling covers only part of them.
- Roads outside the ANUGA domain are not simulated and show zero depth; this does not mean they are dry.
- The ANUGA output is regridded to a 20 m grid using per-triangle (piecewise-constant) values.

## Open questions

- Risk and vehicle passability formulation, including literature-based depth and velocity thresholds and vehicle classes.
- Evacuation formulation, including origins, destinations, single or multiple vehicles, and congestion.
- Routing method.
- Data assimilation method, distinguishing state updating from parameter recalibration.
- Breach hydrograph and breach width over time.
- Cropped simulation domain and mesh for ANUGA.
- Selection of per-edge flood statistics and whether flow direction relative to vehicle travel direction should be considered.
- Validation against the GSI inundation extent.
