"""
Feature engineering for F1 race analysis.

This module transforms ingested FastF1 race-lap data into
analysis-ready features.

Important:
- Raw lap data must remain unchanged.
- Derived quantities are explicitly named as proxies where appropriate.
- No feature should silently delete observations.
"""

from __future__ import annotations

import pandas as pd


def validate_lap_data(df: pd.DataFrame) -> None:
    """
    Validate that the dataframe contains the minimum columns
    required for basic race feature engineering.
    """

    required_columns = {
        "Driver",
        "LapNumber",
        "Compound",
        "TyreLife",
        "Stint",
        "TrackStatus",
    }

    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )


def add_basic_race_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add basic non-model-dependent race features.

    Does not modify the original dataframe.
    """

    validate_lap_data(df)

    out = df.copy()

    # Race-relative lap number
    out["RaceLap"] = out["LapNumber"].astype("Int64")

    # Tyre age at the beginning/end of the lap, depending on
    # how FastF1 represents TyreLife.
    out["TyreAge"] = pd.to_numeric(
        out["TyreLife"],
        errors="coerce"
    )

    # Preserve the original track-status information.
    out["TrackStatusRaw"] = out["TrackStatus"].astype("string")

    return out


def add_fuel_load_proxy(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add a normalized race-position proxy for fuel load.

    This does NOT estimate actual fuel mass.

    FuelLoadProxy:
        ~1.0 at the beginning of the race
        ~0.0 at the end of the race

    The proxy represents the expected monotonic decrease in
    fuel load with race progress.
    """

    out = df.copy()

    max_lap = out["LapNumber"].max()

    if pd.isna(max_lap) or max_lap <= 1:
        raise ValueError(
            "Cannot construct FuelLoadProxy from invalid lap range."
        )

    out["FuelLoadProxy"] = (
        1.0
        - (out["LapNumber"] - 1)
        / (max_lap - 1)
    )

    return out