"""Load calibrated pit loss values with a safe fallback."""

import pickle
import re
from math import isfinite

from api.config.paths import SAVED_MODELS_PATH

MODEL_PATH = SAVED_MODELS_PATH / "pitstop_loss.pkl"
DEFAULT_PITSTOP_LOSS_SECONDS = 24.0


def _load_pitstop_model() -> dict:
    try:
        with MODEL_PATH.open("rb") as model_file:
            model = pickle.load(model_file)
    except (OSError, EOFError, pickle.PickleError):
        return {}
    return model if isinstance(model, dict) else {}


PITSTOP_MODEL = _load_pitstop_model()


def get_pitstop_time(track: str) -> float:
    track = track.strip().lower()
    track = re.sub(r"_\d{4}$", "", track)
    normalized_model = {
        str(key).strip().lower(): value for key, value in PITSTOP_MODEL.items()
    }
    value = normalized_model.get(track)
    if value is None:
        matching = [
            pit_loss
            for key, pit_loss in normalized_model.items()
            if key.startswith(track + "_")
        ]
        value = max(matching) if matching else DEFAULT_PITSTOP_LOSS_SECONDS
    try:
        value = float(value)
    except (TypeError, ValueError):
        return DEFAULT_PITSTOP_LOSS_SECONDS
    return value if isfinite(value) and value > 0 else DEFAULT_PITSTOP_LOSS_SECONDS
