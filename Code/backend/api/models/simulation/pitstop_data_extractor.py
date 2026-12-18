"""Extract pit loss from recorded pit-in and pit-out laps."""

import pickle

import pandas as pd
from api.config.paths import FULL_LAPS_PATH, PITSTOP_DATA_PATH, SAVED_MODELS_PATH


def build_pitstop_model() -> dict[str, float]:
    files = sorted(FULL_LAPS_PATH.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No race lap files found in {FULL_LAPS_PATH}")

    all_records = []
    for file_path in files:
        laps = pd.read_parquet(file_path)
        required = {
            "Driver", "LapNumber", "PitInTime", "LapTimeSeconds", "Compound", "Track"
        }
        if not required.issubset(laps.columns):
            continue

        laps["LapNumber"] = pd.to_numeric(laps["LapNumber"], errors="coerce")
        laps["LapTimeSeconds"] = pd.to_numeric(
            laps["LapTimeSeconds"], errors="coerce"
        )
        for _, pit_lap in laps.loc[laps["PitInTime"].notna()].iterrows():
            driver_laps = laps.loc[laps["Driver"] == pit_lap["Driver"]]
            lap_number = pit_lap["LapNumber"]
            previous_laps = driver_laps.loc[
                driver_laps["LapNumber"].between(lap_number - 3, lap_number - 1)
                & driver_laps["PitInTime"].isna(),
                "LapTimeSeconds",
            ]
            next_lap = driver_laps.loc[
                driver_laps["LapNumber"] == lap_number + 1,
                "LapTimeSeconds",
            ]
            if previous_laps.empty or next_lap.empty:
                continue
            baseline = previous_laps.mean()
            pit_loss = pit_lap["LapTimeSeconds"] + next_lap.iloc[0] - 2 * baseline
            if not 10 < pit_loss < 45:
                continue
            all_records.append(
                {
                    "Driver": pit_lap["Driver"],
                    "LapNumber": lap_number,
                    "PitLoss": float(pit_loss),
                    "Compound": pit_lap["Compound"],
                    "Track": pit_lap["Track"],
                    "RaceYear": pit_lap.get("RaceYear"),
                }
            )

    pitstop_data = pd.DataFrame(all_records)
    if pitstop_data.empty:
        raise ValueError("No valid pit stop observations were found")
    model = (
        pitstop_data.groupby("Track", observed=True)["PitLoss"]
        .median()
        .to_dict()
    )
    model = {str(track): float(loss) for track, loss in model.items()}

    SAVED_MODELS_PATH.mkdir(parents=True, exist_ok=True)
    PITSTOP_DATA_PATH.mkdir(parents=True, exist_ok=True)
    with (SAVED_MODELS_PATH / "pitstop_loss.pkl").open("wb") as model_file:
        pickle.dump(model, model_file)
    pitstop_data.to_parquet(PITSTOP_DATA_PATH / "pitstop_dataset.parquet", index=False)
    return model


if __name__ == "__main__":
    print(build_pitstop_model())
