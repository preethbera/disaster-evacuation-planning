# Running ANUGA on Kaggle

Note: The Kaggle notebook only runs script `01` (`scripts/01_run_flood.py`); everything else (mapping, inspection, and downstream stages) runs on the PC.

1. Upload the filled DEM (`data/interim/joso_dem_10m_utm54n_filled.tif`) as a Kaggle dataset (for example, `joso-dem`). Code is pulled directly from GitHub, so do not upload code as a Kaggle dataset.
2. Create a new Kaggle notebook with **CPU only** and **Internet on**. Add the DEM dataset (`joso-dem`) as an input.
3. Run notebook cells to install ANUGA, clone the repository, place the DEM in `data/interim/`, install `evac` in editable mode, and run script `01` (unverified on Kaggle; replace `<repo-url>` and check `/kaggle/input/<dataset-slug>/`):

   ```bash
   pip install anuga
   ```

   ```bash
   git clone <repo-url> /kaggle/working/Project
   cd /kaggle/working/Project
   mkdir -p data/interim
   cp /kaggle/input/joso-dem/joso_dem_10m_utm54n_filled.tif data/interim/joso_dem_10m_utm54n_filled.tif
   pip install -e . --no-deps
   python scripts/01_run_flood.py --config configs/flood/anuga_test.yaml
   ```

   When you push code updates later, pull them in `/kaggle/working/Project` with `git pull` instead of re-cloning.
4. Download `data/processed/flood/anuga_test/flood.nc` from Kaggle (via the Output panel after **Save Version**, or from the `/kaggle/working/Project` file browser; unverified) and place it at `data/processed/flood/anuga_test/flood.nc` on the PC. Then run stages `02` and `03` on the PC:

   ```bash
   python scripts/02_map_to_edges.py --run anuga_test
   python scripts/03_inspect_edges.py --run anuga_test
   ```
