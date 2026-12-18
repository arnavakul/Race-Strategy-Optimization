# 1. Load trained model

# 2. Load encoders

# 3. Convert race state
#    into ML features

# 4. Predict normalized pace

# 5. Return prediction

import warnings
from functools import lru_cache

import joblib
import pandas as pd
from api.config.paths import SAVED_MODELS_PATH

MODEL_PATH = SAVED_MODELS_PATH / "driver_pace_model_v1.pkl"
ENCODERS_PATH = SAVED_MODELS_PATH / "driver_pace_encoders.pkl"
PACE_BASELINE = 4.0


@lru_cache(maxsize=1)
def _load_models():
    """Load optional pace artifacts on first use, independent of cwd."""
    if not MODEL_PATH.is_file() or not ENCODERS_PATH.is_file():
        return None, None
    try:
        with warnings.catch_warnings():
            # NumPy 2.5 warns while joblib restores sklearn tree array shapes;
            # the serialized model remains usable and prediction is checked.
            warnings.filterwarnings(
                "ignore",
                category=DeprecationWarning,
                module=r"joblib\.numpy_pickle",
            )
            model = joblib.load(MODEL_PATH)
        if hasattr(model, "n_jobs"):
            # Per-lap inference is a single row; spawning all workers each lap
            # is slower and floods output with sklearn joblib warnings.
            model.n_jobs = 1
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                category=DeprecationWarning,
                module=r"joblib\.numpy_pickle",
            )
            encoders = joblib.load(ENCODERS_PATH)
        return model, encoders
    except (OSError, ValueError, EOFError):
        return None, None

def encode_value(encoder, value):
    """Encode labels case-insensitively; return None for unseen categories."""
    if not isinstance(value, str):
        return None
    normalized = value.strip().casefold()
    for index, label in enumerate(encoder.classes_):
        if str(label).strip().casefold() == normalized:
            return index
    return None

def predict_driver_pace(
    driver,team,track,compound,tyre_life,position,stint,race_year
):
    model, encoders = _load_models()
    if model is None:
        return PACE_BASELINE

    driver_encoded = (
        encode_value(
            encoders["Driver"], driver
        )
    )
    
    #Team Encoded
    team_encoded = (
        encode_value(
            encoders["Team"], team
        )
    )
    
    #Track Encoded
    track_encoded = (
        encode_value(
            encoders["Track"], track
        )
    )
    
    #Compound Encoded
    compound_encoded = (
        encode_value(
            encoders["Compound"], compound
        )
    )

    if any(
        value is None
        for value in (
            driver_encoded,
            team_encoded,
            track_encoded,
            compound_encoded,
        )
    ):
        return float(encoders.get("NormalizedLapTimeMean", PACE_BASELINE))
    
    features = pd.DataFrame([{
        "Driver":driver_encoded,
        "Team":team_encoded,
        "Track":track_encoded,
        "Compound":compound_encoded,
        "TyreLife":tyre_life,
        "Stint":stint,
        "RaceYear":race_year
    }])
    
    prediction = model.predict(
        features
    )[0]
    
    return prediction

if __name__ == "__main__":

    scenarios = [

        ("VER","Red Bull","bahrain","SOFT",2,1,1,2024),

        ("VER","Red Bull","bahrain","MEDIUM",10,1,1,2024),

        ("VER","Red Bull","bahrain","HARD",25,1,2,2024),

        ("NOR","McLaren","bahrain","MEDIUM",12,2,1,2024),

        ("LEC","Ferrari","bahrain","HARD",30,5,2,2024)
    ]

    for scenario in scenarios:

        prediction = predict_driver_pace(
            *scenario
        )

        print(
            scenario,
            prediction
        )

def get_ml_pace_adjustment(
    driver,team,track,compound,tyre_life,position,stint,race_year
):
    
    prediction = predict_driver_pace(
        driver=driver,
        team=team,
        track=track,
        compound=compound,
        tyre_life=tyre_life,
        position=position,
        stint=stint,
        race_year=race_year
    )
    
    _, encoders = _load_models()
    baseline = (
        float(encoders.get("NormalizedLapTimeMean", PACE_BASELINE))
        if encoders is not None
        else PACE_BASELINE
    )
    # Shrink noisy differences between a predicted normalized pace and the
    # field mean before treating them as an absolute lap-time adjustment.
    return (prediction - baseline) * 0.25
