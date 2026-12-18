# Race Strategy Optimization

Python tools for Formula 1 lap analysis, tyre and fuel modeling, and race strategy simulation. The active simulation package is in `Code/backend`; the smaller `backend/src` package contains separate data ingestion and feature engineering utilities.

## Project layout

- `Code/backend/api/models/simulation`: lap time and race simulation
- `Code/backend/api/models/calibration`: model calibration from stored race laps
- `Code/backend/api/models/evaluation`: lap and strategy validation
- `Code/backend/api/pipeline`: FastF1 data ingestion and preprocessing
- `Code/backend/data`: processed lap files and historical datasets
- `backend/src`: standalone ingestion and feature engineering modules
- `Code/archive`: archived experiments and documents

Runtime model artifacts are stored under `Code/backend/api/models/saved_models` and are generated locally from the included data.

## Setup

From the repository root, install the pinned dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run backend commands from `Code/backend`, so the `api` package resolves:

```powershell
cd Code/backend
python -m pytest test -q
```

## Calibrate and validate

From `Code/backend`:

```powershell
python -m api.models.calibration.build_fuel_model
python -m api.features.fuel_correction
python -m api.models.pace_models.base_pace_model
python -m api.models.pace_models.driver_pace_model
python -m api.models.simulation.pitstop_data_extractor
python -m api.models.evaluation.validate_stint
```

Fuel calibration uses race lap data already in `data/processed/full_laps`. Fuel corrected lap features are rebuilt from `data/processed/clean_laps`. The FastF1 pipeline can fetch missing sessions when run; it writes to the backend data and cache folders.

The simulation can also be run directly:

```powershell
python -m api.models.simulation.race_executor
```

## Tests and checks

From the repository root:

```powershell
python -m pytest Code/backend/test -q
python -m compileall -q Code/backend backend
ruff check Code/backend/api Code/backend/test backend
```
