"""Load and validate the calibrated fuel sensitivity model."""

import pickle

from api.config.paths import SAVED_MODELS_PATH

MODEL_PATH = SAVED_MODELS_PATH / "fuel_model.pkl"
DEFAULT_FUEL_EFFECT_PER_KG = 0.03


def get_fuel_effect_per_kg() -> float:
    """Return seconds saved per kilogram of fuel burned.

    The physical prior keeps simulations usable before calibration has run.
    Invalid or stale artifacts are rejected instead of poisoning all lap times.
    """
    try:
        with MODEL_PATH.open("rb") as model_file:
            model = pickle.load(model_file)
        effect = float(model["fuel_effect_per_kg"])
    except (OSError, EOFError, KeyError, TypeError, ValueError, pickle.PickleError):
        return DEFAULT_FUEL_EFFECT_PER_KG

    if not 0.005 <= effect <= 0.06:
        return DEFAULT_FUEL_EFFECT_PER_KG
    return effect
