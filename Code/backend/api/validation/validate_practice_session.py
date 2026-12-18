import os

from api.models.weekend.practice_session_analyzer import (
    analyze_all_drivers,
    calculate_consistency,
    calculate_degradation_rate,
    calculate_long_run_confidence,
    calculate_representative_pace,
    get_best_lap,
    get_representative_laps,
    load_weekend_data,
)

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.dirname(__file__)
    )
)

TRACK = "austria"
YEAR = 2026

weekend_df = load_weekend_data(

    os.path.join(
        BASE_DIR,
        "data",
        "processed",
        "FP1",
        "clean_laps",
        f"{TRACK}_{YEAR}_FP1_clean.parquet"
    ),

    os.path.join(
        BASE_DIR,
        "data",
        "processed",
        "FP2",
        "clean_laps",
        f"{TRACK}_{YEAR}_FP2_clean.parquet"
    ),

    os.path.join(
        BASE_DIR,
        "data",
        "processed",
        "FP3",
        "clean_laps",
        f"{TRACK}_{YEAR}_FP3_clean.parquet"
    )

)

print("\n")
print("=" * 90)
print(f"{TRACK.upper()} {YEAR} PRACTICE VALIDATION")
print("=" * 90)


drivers = sorted(
    weekend_df["Driver"].dropna().unique()
)


for driver in drivers:

    representative = get_representative_laps(
        weekend_df,
        driver
    )

    print("\n")
    print("-" * 90)
    print(driver)
    print("-" * 90)

    if representative is None:

        print("Representative stint : NONE")

        continue

    laps = representative["laps"]

    degradation = calculate_degradation_rate(
        weekend_df,
        driver
    )
    print(
        f"Session        : {representative['session']}"
    )

    print(
        f"Compound        : {representative['compound']}"
    )

    print(
        f"Fresh Tyre      : {representative['fresh_tyre']}"
    )

    print(
        f"Representative  : {representative['length']} laps"
    )
    
    

    print(
        f"Confidence      : "
        f"{calculate_long_run_confidence(representative)}"
    )

    print(
        f"Best Lap        : "
        f"{get_best_lap(weekend_df, driver):.3f}"
    )

    print(
        f"Race Pace       : "
        f"{calculate_representative_pace(weekend_df, driver):.3f}"
    )

    print(
        f"Consistency     : "
        f"{calculate_consistency(weekend_df, driver):.3f}"
    )

    print(
        f"Deg Rate        : "
        f"{degradation['rate']:.4f}"
    )

    print(
        f"Regression R²   : "
        f"{degradation['r2']:.3f}"
    )

    print("\nRepresentative Laps")

    print(

        laps[
            [

                "LapNumber",

                "Compound",

                "TyreLife",

                "FuelCorrectedLapTime"

            ]

        ]

    )


print("\n")
print("=" * 90)
print("ALL DRIVER SUMMARY")
print("=" * 90)

quali, race = analyze_all_drivers(
    weekend_df
)

print(
    race.sort_values(
        "long_run_pace"
    ).reset_index(drop=True)
)

print("\n")
print("=" * 90)
print("SUMMARY STATISTICS")
print("=" * 90)

print()

print(
    f"Drivers Analysed : {len(race)}"
)

print(
    f"Drivers With Long Runs : "
    f"{race['long_run_pace'].notna().sum()}"
)

print(
    f"Average Race Pace : "
    f"{race['long_run_pace'].mean():.3f}"
)

print(
    f"Average Degradation : "
    f"{race['degradation_rate'].mean():.4f}"
)

print(
    f"Average Consistency : "
    f"{race['consistency'].mean():.3f}"
)

print()

print("Confidence Distribution")

print(

    race["confidence"]

    .value_counts()

)