
import fastf1
import pandas as pd
from api.config.paths import CACHE_PATH, DATA_PATH

TRACKS = [
    "Abu Dhabi",
    "Austria",
    "Bahrain",
    "Barcelona",
    "Brazil",
    "COTA",
    "Hungary",
    "Jeddah",
    "Melbourne",
    "Monaco",
    "Monza",
    "Montreal",
    "Qatar",
    "Silverstone",
    "Singapore",
    "Spa",
    "Suzuka"
]

YEARS = [
    2022,
    2023,
    2024,
    2025
]

OUTPUT_FOLDER = DATA_PATH / "historical_results"


def get_race_results(
    year,
    track
):

    try:

        CACHE_PATH.mkdir(parents=True, exist_ok=True)
        fastf1.Cache.enable_cache(str(CACHE_PATH))

        print(
            f"Loading {track} {year}"
        )

        session = fastf1.get_session(
            year,
            track,
            "R"
        )

        session.load()

        results = session.results

        rows = []

        for _, row in results.iterrows():

            rows.append({

                "Year":
                    year,

                "Track":
                    track,

                "Driver":
                    row["Abbreviation"],

                "Team":
                    row["TeamName"],

                "GridPosition":
                    row["GridPosition"],

                "FinishingPosition":
                    row["Position"],

                "Points":
                    row["Points"],

                "ClassifiedPosition":
                    row["ClassifiedPosition"]
            })

        return rows

    except Exception as e:  # noqa: BLE001 - isolate failures to one downloaded event

        print(
            f"Failed {track} {year}"
        )

        print(e)

        return []


def build_results_database():

    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    all_rows = []

    for track in TRACKS:

        for year in YEARS:

            all_rows.extend(
                get_race_results(
                    year,
                    track
                )
            )

    results_df = pd.DataFrame(
        all_rows
    )

    save_file = OUTPUT_FOLDER / "race_results.parquet"

    results_df.to_parquet(
        save_file,
        index=False
    )

    results_df.to_csv(
        save_file.with_suffix(".csv"),
        index=False
    )

    print(
        "\nSaved:"
    )

    print(
        save_file
    )

    print(
        results_df.head()
    )

    print(
        results_df.shape
    )


if __name__ == "__main__":

    build_results_database()
