import pandas as pd
from scipy.stats import linregress


def load_weekend_data(
    fp1_file,
    fp2_file,
    fp3_file
):

    fp1 = pd.read_parquet(fp1_file)

    fp2 = pd.read_parquet(fp2_file)

    fp3 = pd.read_parquet(fp3_file)

    return pd.concat(
        [fp1, fp2, fp3],
        ignore_index=True
    )

def get_driver_laps(session_df, driver):
    return session_df[
        session_df["Driver"] == driver
    ].copy()

def filter_valid_laps(driver_laps):
    """
    Returns only clean representative laps.
    Every downstream metric should use this function.
    """

    filtered = driver_laps.copy()

    # Accurate laps only
    filtered = filtered[
        filtered["IsAccurate"] == True
    ]

    # Green flag running only
    filtered = filtered[
        filtered["TrackStatus"] == "1"
    ]

    # Remove missing lap times
    filtered = filtered.dropna(
        subset=["FuelCorrectedLapTime"]
    )

    if filtered.empty:
        return filtered

    # Remove obvious outliers
    q1 = filtered["FuelCorrectedLapTime"].quantile(0.25)
    q3 = filtered["FuelCorrectedLapTime"].quantile(0.75)

    iqr = q3 - q1

    filtered = filtered[
        (
            filtered["FuelCorrectedLapTime"]
            >= q1 - 1.5 * iqr
        )
        &
        (
            filtered["FuelCorrectedLapTime"]
            <= q3 + 1.5 * iqr
        )
    ]

    return filtered.reset_index(drop=True)

def detect_stints(driver_laps):
    """
    Detect tyre stints separately for every practice session.

    Prevents FP1/FP2/FP3 stints with the same stint number from
    being merged together.
    """

    if driver_laps.empty:
        return []

    stints = []

    # ----------------------------
    # Determine session column
    # ----------------------------

    if "Session" in driver_laps.columns:
        session_column = "Session"

    elif "SessionName" in driver_laps.columns:
        session_column = "SessionName"

    else:
        # Fallback if no session exists
        session_column = None

    # ----------------------------
    # Grouping
    # ----------------------------

    if session_column is None:

        grouped = driver_laps.groupby(
            "Stint"
        )

    else:

        grouped = driver_laps.groupby(
            [
                session_column,
                "Stint"
            ]
        )

    # ----------------------------
    # Build stint list
    # ----------------------------

    for key, stint_df in grouped:

        stint_df = stint_df.sort_values(
            "LapNumber"
        )

        if session_column is None:

            session_name = "UNKNOWN"

            stint_id = key

        else:

            session_name, stint_id = key

        stints.append({

            "session": session_name,

            "stint": int(stint_id),

            "compound": stint_df["Compound"].mode().iloc[0],

            "fresh_tyre": bool(
                stint_df["FreshTyre"].iloc[0]
            ),

            "start_lap": int(
                stint_df["LapNumber"].min()
            ),

            "end_lap": int(
                stint_df["LapNumber"].max()
            ),

            "length": len(stint_df),

            "laps": stint_df.reset_index(drop=True)

        })

    return stints


def select_representative_stint(stints):
    """
    Select the stint that best represents Sunday's race pace.

    A score is assigned to every stint rather than simply
    choosing the longest one.
    """

    if not stints:
        return None

    best_stint = None
    best_score = float("-inf")

    for stint in stints:

        score = 0

        laps = stint["laps"]

        average_pace = laps[
            "FuelCorrectedLapTime"
        ].mean()

        consistency = laps[
            "FuelCorrectedLapTime"
        ].std()

        # -------------------------
        # Long runs are valuable
        # -------------------------

        if stint["length"] >= 15:
            score += 40

        elif stint["length"] >= 10:
            score += 30

        elif stint["length"] >= 8:
            score += 20

        else:
            score -= 100

        # -------------------------
        # Medium and Hard are more
        # representative than Soft
        # -------------------------

        if stint["compound"] == "MEDIUM":
            score += 30

        elif stint["compound"] == "HARD":
            score += 25

        elif stint["compound"] == "SOFT":
            score += 10

        # -------------------------
        # Fresh tyre bonus
        # -------------------------

        if stint["fresh_tyre"]:
            score += 10

        # -------------------------
        # Stable pace bonus
        # -------------------------

        if consistency < 0.6:
            score += 20

        elif consistency < 1.0:
            score += 10

        else:
            score -= 20

        # -------------------------
        # Unrealistically slow run
        # -------------------------

        if average_pace > 80:
            score -= 100

        stint["score"] = score

        if score > best_score:

            best_score = score

            best_stint = stint

    return best_stint


def clean_representative_stint(
    stint
):
    """
    Clean a representative long-run by removing warmup,
    traffic and abnormal laps.
    """

    laps = stint["laps"].copy()

    # Remove warmup

    laps = laps[
        laps["TyreLife"] > 2
    ]

    if len(laps) < 5:
        return laps

    # Remove pit laps if available

    if "PitOutTime" in laps.columns:

        laps = laps[
            laps["PitOutTime"].isna()
        ]

    if "PitInTime" in laps.columns:

        laps = laps[
            laps["PitInTime"].isna()
        ]

    q1 = laps[
        "FuelCorrectedLapTime"
    ].quantile(0.25)

    q3 = laps[
        "FuelCorrectedLapTime"
    ].quantile(0.75)

    iqr = q3 - q1

    laps = laps[

        (
            laps["FuelCorrectedLapTime"]
            >= q1 - 1.5 * iqr
        )

        &

        (
            laps["FuelCorrectedLapTime"]
            <= q3 + 1.5 * iqr
        )

    ]

    return laps.reset_index(drop=True)



def get_representative_laps(
    session_df,
    driver
):
    """
    Returns the driver's representative long run.
    """

    driver_laps = get_driver_laps(
        session_df,
        driver
    )

    driver_laps = filter_valid_laps(
        driver_laps
    )

    if driver_laps.empty:
        return None

    stints = detect_stints(
        driver_laps
    )

    representative = select_representative_stint(
        stints
    )

    if representative is None:
        return None

    laps = clean_representative_stint(
        representative
    )

    if len(laps) < 5:
        return None

    return {

        "laps": laps,

        "session": representative["session"],

        "compound": representative["compound"],

        "length": representative["length"],

        "fresh_tyre": representative["fresh_tyre"],

        "score": representative["score"]

    }

def calculate_long_run_confidence(
    representative
):

    if representative is None:
        return "NONE"

    n = len(representative["laps"])

    if n >= 12:
        return "HIGH"

    if n >= 8:
        return "MEDIUM"

    return "LOW"

def get_best_lap(
    session_df,
    driver
):

    driver_laps = get_driver_laps(
        session_df,
        driver
    )

    if driver_laps.empty:
        return None

    return driver_laps[
        "LapTimeSeconds"
    ].min()


def calculate_representative_pace(
    session_df,
    driver
):

    representative = get_representative_laps(
        session_df,
        driver
    )

    if representative is None:
        return None

    laps = representative["laps"]

    return laps[
        "FuelCorrectedLapTime"
    ].mean()

def calculate_degradation_rate(
    session_df,
    driver
):

    representative = get_representative_laps(
        session_df,
        driver
    )

    if representative is None:
        return None

    laps = representative["laps"]

    slope, _, r_value, _, _ = linregress(

        laps["TyreLife"],

        laps["FuelCorrectedLapTime"]

    )

    return {

        "rate": slope,

        "r2": r_value ** 2

    }

def calculate_consistency(
    session_df,
    driver
):

    representative = get_representative_laps(
        session_df,
        driver
    )

    if representative is None:
        return None

    laps = representative["laps"]

    return laps[
        "FuelCorrectedLapTime"
    ].std()


def generate_practice_report(
    session_df,
    driver
):

    representative = get_representative_laps(
        session_df,
        driver
    )

    best_lap = get_best_lap(
        session_df,
        driver
    )

    if representative is None:

        return {

            "driver": driver,

            "best_lap": None,

            "long_run_pace": None,

            "degradation_rate": None,

            "degradation_r2": None,

            "consistency": None,

            "confidence": "NONE",

            "score": None

        }

    laps = representative["laps"]

    long_run_pace = laps[
        "FuelCorrectedLapTime"
    ].mean()

    consistency = laps[
        "FuelCorrectedLapTime"
    ].std()

    slope, _, r_value, _, _ = linregress(

        laps["TyreLife"],

        laps["FuelCorrectedLapTime"]

    )

    return {

        "driver": driver,

        "best_lap":
            round(float(best_lap), 3),

        "long_run_pace":
            round(float(long_run_pace), 3),

        "degradation_rate":
            round(float(slope), 4),

        "degradation_r2":
            round(float(r_value ** 2), 3),

        "consistency":
            round(float(consistency), 3),

        "confidence":
            calculate_long_run_confidence(
                representative
            ),

        "score":
            representative["score"]

    }


def analyze_all_drivers(
    session_df
):

    reports = []

    drivers = sorted(
        session_df[
            "Driver"
        ].unique()
    )

    for driver in drivers:

        report = (
            generate_practice_report(
                session_df,
                driver
            )
        )

        reports.append(
            report
        )

    rankings = pd.DataFrame(
        reports
    )

    quali_rankings = rankings.sort_values(
        by="best_lap",
        ascending=True
    )

    race_rankings = rankings.sort_values(
        by="long_run_pace",
        ascending=True
    )

    return quali_rankings, race_rankings


if __name__ == "__main__":

    weekend_df = load_weekend_data(

        r"data\processed\FP1\clean_laps\austria_2026_FP1_clean.parquet",

        r"data\processed\FP2\clean_laps\austria_2026_FP2_clean.parquet",

        r"data\processed\FP3\clean_laps\austria_2026_FP3_clean.parquet"

    )

    driver = "VER"

    representative = get_representative_laps(
        weekend_df,
        driver
    )

    stints = detect_stints(
        filter_valid_laps(
            get_driver_laps(
                weekend_df,
                driver
            )
        )
    )

    print("\nDetected Stints\n")

    for stint in stints:

        print(

            f"Stint {stint['stint']} | "

            f"{stint['compound']} | "

            f"{stint['length']} laps | "

            f"Fresh={stint['fresh_tyre']} | "

            f"Score={stint.get('score', '-')}"
        )

    print(f"\n========== {driver} ==========\n")

    if representative is None:

        print("No representative long run found.")

    else:

        print(f"Compound       : {representative['compound']}")
        print(f"Fresh Tyre     : {representative['fresh_tyre']}")
        print(f"Stint Score  : {representative['score']}")
        print(f"Representative : {representative['length']} laps")
        print(f"Confidence     : {calculate_long_run_confidence(representative)}")

        laps = representative["laps"]

        print("\nValidation Checks")

        print(
            "Sessions:",
            laps["Session"].unique()
        )

        print(
            "Compounds:",
            laps["Compound"].unique()
        )

        print(
            "Drivers:",
            laps["Driver"].unique()
        )

        print(
            "Lap count:",
            len(laps)
        )

        slope, _, r_value, _, _ = linregress(
            laps["TyreLife"],
            laps["FuelCorrectedLapTime"]
        )

        print(f"Pace           : {laps['FuelCorrectedLapTime'].mean():.3f}")
        print(f"Consistency    : {laps['FuelCorrectedLapTime'].std():.3f}")
        print(f"Deg Rate       : {slope:.4f}")
        print(f"Regression R²  : {r_value**2:.3f}")

        print("\nRepresentative Laps\n")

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

    print("\n========== ALL DRIVERS ==========\n")

    quali, race = analyze_all_drivers(
        weekend_df
    )

    print(race)
