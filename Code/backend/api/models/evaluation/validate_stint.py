"""Compare deterministic lap-model predictions with recorded race laps."""

from typing import Any

import pandas as pd
from api.config.paths import FULL_LAPS_PATH
from api.models.evaluation.metrics import mae, rmse
from api.models.simulation.fuel_state import (
    FUEL_BURN_PER_LAP_KG,
    RACE_STARTING_FUEL_KG,
    FuelState,
)
from api.models.simulation.lap_time_engine import compute_lap_time


def validate_stint(
    track: str,
    year: int,
    driver: str,
    compound: str,
    start_lap: int,
    end_lap: int,
) -> dict[str, Any]:
    if start_lap < 1 or end_lap < start_lap:
        raise ValueError("Lap range must satisfy 1 <= start_lap <= end_lap")

    file_path = FULL_LAPS_PATH / f"{track}_{year}_full.parquet"
    session = pd.read_parquet(file_path)
    session_laps = pd.to_numeric(session["LapNumber"], errors="coerce")
    total_laps = int(session_laps.max())
    selected = session.loc[
        (session["Driver"] == driver)
        & (session["Compound"].astype(str).str.upper() == compound.upper())
        & session_laps.between(start_lap, end_lap)
    ].copy()

    if "IsAccurate" in selected:
        selected = selected[selected["IsAccurate"].fillna(False)]
    selected = selected.dropna(
        subset=["LapNumber", "LapTimeSeconds", "TyreLife", "Stint", "Team"]
    )
    selected = selected.sort_values("LapNumber")
    if selected.empty:
        raise ValueError("No accurate laps found for the requested filters")

    first_lap = int(selected["LapNumber"].iloc[0])
    fuel = FuelState(
        starting_fuel=max(
            0.0,
            RACE_STARTING_FUEL_KG - FUEL_BURN_PER_LAP_KG * (first_lap - 1),
        ),
        fuel_burn_per_lap=FUEL_BURN_PER_LAP_KG,
    )
    actual_laps = selected["LapTimeSeconds"].astype(float).tolist()
    predicted_laps = []
    for row in selected.itertuples(index=False):
        prediction = compute_lap_time(
            track=f"{track}_{year}",
            compound=compound.upper(),
            tyre_age=max(0, int(row.TyreLife) - 1),
            fuel_correction=fuel.get_fuel_correction(),
            current_lap=int(row.LapNumber),
            total_laps=total_laps,
            driver=driver,
            team=str(row.Team),
            position=int(row.Position) if pd.notna(row.Position) else 1,
            stint=int(row.Stint),
            race_year=year,
            include_stochastic=False,
        )
        predicted_laps.append(prediction["lap_time"])
        fuel.burn_fuel()

    return {
        "track": track,
        "year": year,
        "driver": driver,
        "compound": compound.upper(),
        "start_lap": start_lap,
        "end_lap": end_lap,
        "laps_compared": len(actual_laps),
        "mae": mae(actual_laps, predicted_laps),
        "rmse": rmse(actual_laps, predicted_laps),
        "actual_laps": actual_laps,
        "predicted_laps": predicted_laps,
        "simulated_total_time": float(sum(predicted_laps)),
    }


if __name__ == "__main__":
    result = validate_stint(
        track="bahrain",
        year=2024,
        driver="VER",
        compound="SOFT",
        start_lap=1,
        end_lap=15,
    )
    print(result)
