"""Build per-track baseline pace artifacts from cleaned race laps."""

import pickle

import pandas as pd
from api.config.paths import CLEAN_LAPS_PATH, SAVED_MODELS_PATH


def build_base_pace_model() -> dict[str, float]:
    track_base_pace = {}
    for file_path in sorted(CLEAN_LAPS_PATH.glob("*.parquet")):
        laps = pd.read_parquet(file_path, columns=["LapTimeSeconds"])
        lap_times = pd.to_numeric(laps["LapTimeSeconds"], errors="coerce")
        lap_times = lap_times[lap_times.between(45, 180)]
        if lap_times.empty:
            continue

        # Keep the fastest decile to limit traffic and slow-lap effects.
        cutoff = lap_times.quantile(0.10)
        base_pace = float(lap_times[lap_times <= cutoff].median())
        track_key = file_path.stem.removesuffix("_clean").lower()
        track_base_pace[track_key] = round(base_pace, 3)

    if not track_base_pace:
        raise ValueError(f"No usable cleaned race laps found in {CLEAN_LAPS_PATH}")

    SAVED_MODELS_PATH.mkdir(parents=True, exist_ok=True)
    output_path = SAVED_MODELS_PATH / "track_base_pace.pkl"
    with output_path.open("wb") as model_file:
        pickle.dump(track_base_pace, model_file)
    return track_base_pace


if __name__ == "__main__":
    print(build_base_pace_model())
