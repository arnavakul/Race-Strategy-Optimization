"""Estimate fuel sensitivity from race laps while controlling tyre wear.

Fuel load is not present in the historical lap files, so this estimates its
effect from within-race lap progression. Tyre age (including a quadratic wear
term), compound, and driver pace are controlled for. Calibration is explicit: merely
importing this module never scans data or rewrites a model artifact.
"""

from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from api.config.paths import FULL_LAPS_PATH, SAVED_MODELS_PATH
from api.models.simulation.fuel_model import DEFAULT_FUEL_EFFECT_PER_KG

FUEL_BURN_PER_LAP_KG = 1.8
MIN_ROWS_PER_RACE = 100
MIN_DRIVERS_PER_RACE = 5
MIN_EFFECT_PER_KG = 0.005
MAX_EFFECT_PER_KG = 0.06


def _estimate_race_slope(frame: pd.DataFrame) -> float | None:
    required = {"Driver", "LapNumber", "LapTimeSeconds", "TyreLife", "Compound"}
    if not required.issubset(frame.columns):
        return None

    data = frame.copy()
    for column in ("LapNumber", "LapTimeSeconds", "TyreLife"):
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna(subset=list(required))
    data = data[
        data["LapTimeSeconds"].between(45, 180)
        & data["LapNumber"].gt(0)
        & data["TyreLife"].gt(0)
    ]
    if "IsAccurate" in data:
        data = data[data["IsAccurate"].fillna(False).astype(bool)]
    if "PitInTime" in data:
        data = data[data["PitInTime"].isna()]
    if "PitOutTime" in data:
        data = data[data["PitOutTime"].isna()]

    if len(data) < MIN_ROWS_PER_RACE or data["Driver"].nunique() < MIN_DRIVERS_PER_RACE:
        return None

    numeric = pd.DataFrame(
        {
            "race_lap": data["LapNumber"].astype(float),
            "tyre_age": data["TyreLife"].astype(float),
            "tyre_age_sq": data["TyreLife"].astype(float) ** 2,
        },
        index=data.index,
    )
    # Driver intercepts control for baseline pace. Stint fixed effects are
    # intentionally omitted: within a stint, race lap and tyre age advance
    # together, so stint effects make fuel statistically unidentifiable.
    categorical = pd.get_dummies(
        data[["Driver", "Compound"]].astype(str),
        drop_first=True,
        dtype=float,
    )
    design = np.column_stack(
        [np.ones(len(data)), numeric.to_numpy(), categorical.to_numpy()]
    )
    if np.linalg.matrix_rank(design) < design.shape[1]:
        return None

    coefficients, *_ = np.linalg.lstsq(
        design, data["LapTimeSeconds"].to_numpy(dtype=float), rcond=None
    )
    # A negative race-lap slope means lap times improve as fuel is burned.
    return float(coefficients[1])


def estimate_fuel_model(data_dir: Path = FULL_LAPS_PATH) -> dict:
    race_lap_slopes = []
    driver_fits = 0
    for file_path in sorted(Path(data_dir).glob("*.parquet")):
        try:
            data = pd.read_parquet(file_path)
        except (OSError, ValueError):
            continue
        if "Driver" not in data:
            continue
        slope = _estimate_race_slope(data)
        if slope is not None:
            race_lap_slopes.append(slope)
            driver_fits += int(data["Driver"].nunique())

    # Keep only plausible fuel-related trends. If the dataset cannot separate
    # fuel from track evolution, retain the documented physical prior.
    effects = [
        -slope / FUEL_BURN_PER_LAP_KG
        for slope in race_lap_slopes
        if MIN_EFFECT_PER_KG <= -slope / FUEL_BURN_PER_LAP_KG <= MAX_EFFECT_PER_KG
    ]
    effect = (
        float(np.median(effects))
        if effects
        else DEFAULT_FUEL_EFFECT_PER_KG
    )
    return {
        "fuel_effect_per_kg": effect,
        "unit": "seconds_per_kg",
        "method": "median event-level race-lap regression, controlling for driver, compound, and quadratic tyre age",
        "race_fits": len(race_lap_slopes),
        "driver_fits": driver_fits,
        "accepted_fits": len(effects),
        "fuel_burn_per_lap_kg": FUEL_BURN_PER_LAP_KG,
    }


def build_fuel_model(data_dir: Path = FULL_LAPS_PATH, output_path: Path | None = None) -> dict:
    model = estimate_fuel_model(data_dir)
    destination = output_path or SAVED_MODELS_PATH / "fuel_model.pkl"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Path(destination).open("wb") as model_file:
        pickle.dump(model, model_file)
    return model


if __name__ == "__main__":
    print(build_fuel_model())
