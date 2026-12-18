"""
F1 Strategy System - Historical FastF1 ingestion pipeline.

Purpose:
    Download a race weekend, normalize lap data, create a raw/full dataset
    and a cleaned dataset, then save both as Parquet.

This is intentionally a bootstrap pipeline for Levels 0-2 of the project.
Modeling, simulation, and optimization should be built downstream.
"""

from __future__ import annotations

import gc
import logging
import time
from pathlib import Path

import fastf1
import pandas as pd

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

CACHE_DIR = PROJECT_ROOT / "data" / "cache"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
LOG_DIR = PROJECT_ROOT / "logs"

CACHE_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

fastf1.Cache.enable_cache(str(CACHE_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Configuration for the current experiment
# ---------------------------------------------------------------------------

YEARS = [2026]

TRACKS = [
    "Austria",
]

SESSIONS = [
    "FP1",
    "FP2",
    "FP3",
    "Q",
    "R",
]

# IMPORTANT:
# This is currently an assumed correction expressed in seconds per lap.
# It is NOT a validated seconds/kg fuel model.
INITIAL_FUEL_EFFECT_SECONDS_PER_LAP = 0.04

MAX_RETRIES = 5
RETRY_DELAY_SECONDS = 15
RATE_LIMIT_DELAY_SECONDS = 600  # 10 minutes, not one hour


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def convert_time_columns(dataset: pd.DataFrame) -> pd.DataFrame:
    """Convert FastF1 timedelta columns into numeric seconds."""

    dataset = dataset.copy()

    time_columns = [
        "LapTime",
        "Sector1Time",
        "Sector2Time",
        "Sector3Time",
    ]

    for col in time_columns:
        if col in dataset.columns:
            dataset[f"{col}Seconds"] = (
                dataset[col].dt.total_seconds()
            )

    dataset.drop(
        columns=[
            col for col in time_columns
            if col in dataset.columns
        ],
        inplace=True,
    )

    return dataset


def optimize_memory(dataset: pd.DataFrame) -> pd.DataFrame:
    """Reduce dataframe memory usage where it is safe to do so."""

    dataset = dataset.copy()

    categorical_cols = [
        "Driver",
        "Team",
        "Compound",
        "Track",
        "SessionType",
    ]

    for col in categorical_cols:
        if col in dataset.columns:
            dataset[col] = dataset[col].astype("category")

    int_cols = {
        "LapNumber": "int16",
        "TyreLife": "int16",
        "Stint": "int8",
        "Position": "int16",
        "RaceYear": "int16",
    }

    for col, dtype in int_cols.items():
        # Only downcast if there are no missing values.
        if col in dataset.columns and not dataset[col].isna().any():
            dataset[col] = dataset[col].astype(dtype)

    float_cols = [
        "LapTimeSeconds",
        "Sector1TimeSeconds",
        "Sector2TimeSeconds",
        "Sector3TimeSeconds",
        "FuelCorrectedLapTime",
        "NormalizedLapTime",
        "DeltaLapTime",
        "SessionBestLap",
        "GapToSessionBest",
    ]

    for col in float_cols:
        if col in dataset.columns:
            dataset[col] = dataset[col].astype("float32")

    return dataset


def is_rate_limit_error(error: Exception) -> bool:
    """Return True when FastF1 appears to have hit a rate limit."""

    message = str(error)

    return (
        "500 calls/h" in message
        or "RateLimitExceededError" in message
        or "rate limit" in message.lower()
    )


def load_session_with_retry(
    year: int,
    track: str,
    session_type: str,
):
    """Load a FastF1 session with retry handling."""

    session = fastf1.get_session(
        year,
        track,
        session_type,
    )

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            session.load()

            logger.info(
                "Loaded %s %s %s",
                track,
                year,
                session_type,
            )

            return session

        except Exception as error:  # noqa: BLE001 - retry FastF1 failures across backend versions
            logger.warning(
                "Load failed (%d/%d) for %s %s %s: %s",
                attempt,
                MAX_RETRIES,
                track,
                year,
                session_type,
                error,
            )

            if attempt == MAX_RETRIES:
                break

            if is_rate_limit_error(error):
                logger.warning(
                    "Rate limit detected. Sleeping for %d seconds.",
                    RATE_LIMIT_DELAY_SECONDS,
                )
                time.sleep(RATE_LIMIT_DELAY_SECONDS)
            else:
                time.sleep(RETRY_DELAY_SECONDS)

    logger.error(
        "Unable to load %s %s %s after %d attempts.",
        track,
        year,
        session_type,
        MAX_RETRIES,
    )

    return None


# ---------------------------------------------------------------------------
# Feature engineering
# ---------------------------------------------------------------------------

def add_initial_features(clean_laps: pd.DataFrame) -> pd.DataFrame:
    """
    Add only the initial Level-2 features.

    The fuel correction here is deliberately an initial assumption.
    It should later be replaced with a validated fuel-load model.
    """

    clean_laps = clean_laps.copy()

    # -----------------------------------------------------------------------
    # Initial fuel correction
    # -----------------------------------------------------------------------
    #
    # IMPORTANT:
    # Lap number is being used only as a temporary proxy for fuel burn.
    # The coefficient is therefore seconds/lap, not seconds/kg.
    #
    # Since fuel load decreases as the race progresses, raw lap times tend
    # to become faster from fuel burn alone. We therefore ADD the estimated
    # fuel-loss-per-lap component back to normalize laps to an early-race
    # equivalent. This is only a baseline assumption.
    #
    clean_laps["FuelCorrectedLapTime"] = (
        clean_laps["LapTimeSeconds"]
        + INITIAL_FUEL_EFFECT_SECONDS_PER_LAP
        * clean_laps["LapNumber"]
    )

    # -----------------------------------------------------------------------
    # Session normalization
    # -----------------------------------------------------------------------

    fastest = clean_laps["FuelCorrectedLapTime"].min()

    clean_laps["NormalizedLapTime"] = (
        clean_laps["FuelCorrectedLapTime"] - fastest
    )

    # -----------------------------------------------------------------------
    # Delta within stint
    # -----------------------------------------------------------------------

    clean_laps["DeltaLapTime"] = (
        clean_laps
        .groupby(
            ["Driver", "Stint"],
            observed=True,
        )["FuelCorrectedLapTime"]
        .transform(
            lambda x: x - x.iloc[0]
        )
    )

    # -----------------------------------------------------------------------
    # Driver session best
    # -----------------------------------------------------------------------

    clean_laps["SessionBestLap"] = (
        clean_laps
        .groupby("Driver", observed=True)["LapTimeSeconds"]
        .transform("min")
    )

    clean_laps["GapToSessionBest"] = (
        clean_laps["LapTimeSeconds"]
        - clean_laps["SessionBestLap"]
    )

    return clean_laps


# ---------------------------------------------------------------------------
# Session processing
# ---------------------------------------------------------------------------

def process_session(
    year: int,
    track: str,
    session_type: str,
    save_path: Path,
) -> None:
    """Download, clean, feature-engineer and save one session."""

    logger.info(
        "Processing %s %s %s",
        track,
        year,
        session_type,
    )

    session_folder = (
        save_path
        / str(year)
        / track.lower()
        / session_type
    )

    clean_save_path = session_folder / "clean_laps"
    full_save_path = session_folder / "full_laps"

    clean_file = (
        clean_save_path
        / f"{track.lower()}_{year}_{session_type.lower()}_clean.parquet"
    )

    full_file = (
        full_save_path
        / f"{track.lower()}_{year}_{session_type.lower()}_full.parquet"
    )

    # Do not redownload existing data.
    if clean_file.exists() and full_file.exists():
        logger.info(
            "Already processed. Skipping: %s",
            clean_file,
        )
        return

    session = load_session_with_retry(
        year,
        track,
        session_type,
    )

    if session is None:
        return

    if session.laps.empty:
        logger.warning(
            "No laps found for %s %s %s",
            track,
            year,
            session_type,
        )
        return

    required_columns = [
        "Driver",
        "Team",
        "LapNumber",
        "LapTime",
        "Sector1Time",
        "Sector2Time",
        "Sector3Time",
        "Compound",
        "TyreLife",
        "FreshTyre",
        "Stint",
        "TrackStatus",
        "IsAccurate",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in session.laps.columns
    ]

    if missing_columns:
        logger.error(
            "Missing expected FastF1 columns: %s",
            missing_columns,
        )
        return

    full_laps = session.laps[required_columns].copy()

    # Add provenance metadata.
    full_laps["RaceYear"] = year
    full_laps["Track"] = track
    full_laps["SessionType"] = session_type

    # Preserve the complete dataset before cleaning.
    clean_laps = full_laps.copy()

    full_laps = convert_time_columns(full_laps)
    clean_laps = convert_time_columns(clean_laps)

    # -----------------------------------------------------------------------
    # Cleaning
    # -----------------------------------------------------------------------

    clean_laps = clean_laps.dropna(
        subset=[
            "LapTimeSeconds",
            "TyreLife",
        ]
    )

    clean_laps = clean_laps[
        clean_laps["IsAccurate"].fillna(False)
    ].copy()

    # FastF1 TrackStatus is commonly represented as a string, but normalize
    # it defensively before filtering.
    clean_laps["TrackStatus"] = (
        clean_laps["TrackStatus"]
        .astype("string")
        .str.strip()
    )

    clean_laps = clean_laps[
        clean_laps["TrackStatus"] == "1"
    ].copy()

    clean_laps = clean_laps[
        clean_laps["TyreLife"] > 0
    ].copy()

    if clean_laps.empty:
        logger.warning(
            "No valid laps remain after basic cleaning for %s %s %s",
            track,
            year,
            session_type,
        )
        return

    # Remove the extreme upper 1% of lap times as an initial outlier filter.
    # This should eventually be replaced by explicit pit/in/out/traffic
    # classification rather than relying only on a quantile.
    q99 = clean_laps["LapTimeSeconds"].quantile(0.99)

    clean_laps = clean_laps[
        clean_laps["LapTimeSeconds"] < q99
    ].copy()

    if clean_laps.empty:
        logger.warning(
            "No laps remain after outlier filtering for %s %s %s",
            track,
            year,
            session_type,
        )
        return

    # -----------------------------------------------------------------------
    # Initial Level-2 features
    # -----------------------------------------------------------------------

    clean_laps = add_initial_features(clean_laps)

    # -----------------------------------------------------------------------
    # Memory optimization
    # -----------------------------------------------------------------------

    full_laps = optimize_memory(full_laps)
    clean_laps = optimize_memory(clean_laps)

    # -----------------------------------------------------------------------
    # Save
    # -----------------------------------------------------------------------

    clean_save_path.mkdir(parents=True, exist_ok=True)
    full_save_path.mkdir(parents=True, exist_ok=True)

    clean_laps.to_parquet(
        clean_file,
        index=False,
    )

    full_laps.to_parquet(
        full_file,
        index=False,
    )

    log_file = LOG_DIR / "download_log.txt"

    with log_file.open(
        "a",
        encoding="utf-8",
    ) as file:
        file.write(
            f"{track},{year},{session_type}\n"
        )

    logger.info(
        "Saved clean dataset: %s | shape=%s",
        clean_file,
        clean_laps.shape,
    )

    logger.info(
        "Saved full dataset: %s | shape=%s",
        full_file,
        full_laps.shape,
    )

    del full_laps
    del clean_laps
    gc.collect()


# ---------------------------------------------------------------------------
# Weekend pipeline
# ---------------------------------------------------------------------------

def run_weekend_pipeline() -> None:
    """Run the configured race-weekend ingestion pipeline."""

    logger.info("WEEKEND PIPELINE STARTED")

    logger.info(
        "FastF1 cache: %s",
        CACHE_DIR,
    )

    logger.info(
        "Processed data: %s",
        PROCESSED_DIR,
    )

    for track in TRACKS:
        for year in YEARS:
            for session_type in SESSIONS:

                logger.info(
                    "========================================"
                )

                try:
                    process_session(
                        year=year,
                        track=track,
                        session_type=session_type,
                        save_path=PROCESSED_DIR,
                    )

                except Exception:
                    logger.exception(
                        "Unexpected error processing %s %s %s",
                        track,
                        year,
                        session_type,
                    )

                # Avoid immediately hammering the upstream API.
                time.sleep(2)

    logger.info("WEEKEND PIPELINE FINISHED")


if __name__ == "__main__":
    run_weekend_pipeline()
