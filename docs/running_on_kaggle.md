# Running ANUGA on Kaggle

Run ANUGA flood simulations on Kaggle CPU and export `flood.nc`.
This notebook only runs stage `01` (`scripts/01_run_flood.py`).
All mapping, inspection, and downstream stages run on the PC.

## Before you start

1. Push the latest code to GitHub (Kaggle clones it fresh each run).
2. In the Kaggle notebook settings, set **Accelerator = None** and **Internet = On**.
3. Attach the DEM dataset (containing `joso_dem_10m_utm54n_filled.tif`) as input.

## How to use

Cells 1-3 can be run interactively to check setup and the smoke test.
For the full run, use **Save Version -> Save & Run All**.
The notebook stops at the first failing cell, so a failed smoke test prevents the long run.
The full run time is unverified; the estimate is 1 to 2 hours.

## Notebook cells

### Cell 1 - Install ANUGA

```python
!pip install -q anuga
```

### Cell 2 - Get code and DEM

```bash
%%bash
set -euo pipefail
REPO=/kaggle/working/Project
if [ -d "$REPO/.git" ]; then
  git -C "$REPO" pull
else
  git clone https://github.com/preethbera/disaster-evacuation-planning "$REPO"
fi
DEM=$(find /kaggle/input -name "joso_dem_10m_utm54n_filled.tif" -print -quit)
test -n "$DEM" || { echo "Filled DEM not found under /kaggle/input. Attach the DEM dataset."; exit 1; }
mkdir -p "$REPO/data/interim"
cp "$DEM" "$REPO/data/interim/joso_dem_10m_utm54n_filled.tif"
cd "$REPO"
pip install -q -e . --no-deps
python -c "import anuga, rasterio, xarray, netCDF4, yaml, matplotlib, evac; print('imports ok')"
git log --oneline -1
```

### Cell 3 - Smoke test (small and fast)

```bash
%%bash
set -euo pipefail
cd /kaggle/working/Project
python scripts/01_run_flood.py --config configs/flood/anuga_smoke.yaml
test -s data/processed/flood/anuga_smoke/flood.nc && echo "SMOKE TEST PASSED"
```

### Cell 4 - Full run (anuga_v1)

```bash
%%bash
set -euo pipefail
cd /kaggle/working/Project
mkdir -p /kaggle/working/results/anuga_v1
python scripts/01_run_flood.py --config configs/flood/anuga_v1.yaml 2>&1 | tee /kaggle/working/results/anuga_v1/run.log
```

### Cell 5 - Collect results and clean up

```bash
%%bash
set -euo pipefail
cd /kaggle/working/Project
mkdir -p /kaggle/working/results/anuga_smoke /kaggle/working/results/anuga_v1
cp data/processed/flood/anuga_smoke/flood.nc /kaggle/working/results/anuga_smoke/flood.nc
cp data/processed/flood/anuga_v1/flood.nc /kaggle/working/results/anuga_v1/flood.nc
cd /kaggle/working
rm -rf /kaggle/working/Project
ls -lh results/*
```

## After the run

1. Open the notebook's saved version -> **Output** tab -> `results/anuga_v1/` and download `flood.nc` and `run.log`.
2. Put `flood.nc` at `data/processed/flood/anuga_v1/flood.nc` on the PC.
3. Update `times_s` in `configs/inspection.yaml` (for example, `[1800, 7200, 21600, 43200, 86400]`) and run on the PC:

```bash
python scripts/02_map_to_edges.py --run anuga_v1
python scripts/03_inspect_edges.py --run anuga_v1
```

## Notes

- The Output tab keeps only `/kaggle/working` at the end of a **Save & Run All** run.
- The cloned repo is deleted in Cell 5 to keep the Output small, so the raw ANUGA `.sww` files are not kept.
- If a run fails, fix the code, push to GitHub, and run again (a fresh run always clones the latest code).
- Anything not yet tested on Kaggle is unverified (including the full run time and the `max_timestep_s` setting).
