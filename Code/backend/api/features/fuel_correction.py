"""Fuel-load adjustment for historical lap times."""

from pathlib import Path

import pandas as pd
from api.config.paths import CLEAN_LAPS_PATH
from api.models.simulation.fuel_state import (
    FUEL_BURN_PER_LAP_KG,
    FUEL_EFFECT_PER_KG,
)


def add_fuel_corrected_lap_time(
    laps: pd.DataFrame,
    fuel_effect_per_kg: float = FUEL_EFFECT_PER_KG,
    fuel_burn_per_lap_kg: float = FUEL_BURN_PER_LAP_KG,
) -> pd.DataFrame:
    """Return a copy with fuel relief removed from later laps.

    As fuel burns off, a car gets faster. Add that expected gain back to later
    observed laps so each value is comparable at the same fuel load.
    """
    required = {"LapNumber", "LapTimeSeconds"}
    missing = required.difference(laps.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    if fuel_effect_per_kg < 0 or fuel_burn_per_lap_kg < 0:
        raise ValueError("Fuel sensitivity and burn rate must be non-negative")

    out = laps.copy()
    lap_number = pd.to_numeric(out["LapNumber"], errors="coerce")
    lap_time = pd.to_numeric(out["LapTimeSeconds"], errors="coerce")
    gain_per_lap = fuel_effect_per_kg * fuel_burn_per_lap_kg
    out["FuelCorrectedLapTime"] = lap_time + gain_per_lap * (lap_number - 1)
    return out


def add_lap_time_features(
    laps: pd.DataFrame,
    fuel_effect_per_kg: float = FUEL_EFFECT_PER_KG,
    fuel_burn_per_lap_kg: float = FUEL_BURN_PER_LAP_KG,
) -> pd.DataFrame:
    """Recompute fuel-corrected, normalized, and within-stint lap times."""
    out = add_fuel_corrected_lap_time(
        laps,
        fuel_effect_per_kg=fuel_effect_per_kg,
        fuel_burn_per_lap_kg=fuel_burn_per_lap_kg,
    )
    corrected = out["FuelCorrectedLapTime"]
    out["NormalizedLapTime"] = corrected - corrected.min()
    if {"Driver", "Stint"}.issubset(out.columns):
        out["DeltaLapTime"] = out.groupby(
            ["Driver", "Stint"], observed=True
        )["FuelCorrectedLapTime"].transform(lambda values: values - values.iloc[0])
    return out


def rebuild_existing_lap_time_features(
    data_dir: Path = CLEAN_LAPS_PATH,
) -> dict[str, int]:
    """Update derived fuel and lap-time columns in stored clean race files."""
    files = sorted(Path(data_dir).glob("*.parquet"))
    updated = 0
    for file_path in files:
        laps = pd.read_parquet(file_path)
        if not {"LapNumber", "LapTimeSeconds"}.issubset(laps.columns):
            continue
        rebuilt = add_lap_time_features(laps)
        temporary_path = file_path.with_name(f"{file_path.stem}.tmp.parquet")
        rebuilt.to_parquet(temporary_path, index=False)
        temporary_path.replace(file_path)
        updated += 1
    return {"files_found": len(files), "files_updated": updated}


if __name__ == "__main__":
    print(rebuild_existing_lap_time_features())
