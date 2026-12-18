import numpy as np


def mae(actual, predicted):
    actual, predicted = _as_matching_arrays(actual, predicted)
    return float(np.mean(np.abs(actual - predicted)))


def rmse(actual, predicted):
    actual, predicted = _as_matching_arrays(actual, predicted)
    return float(np.sqrt(np.mean(np.square(actual - predicted))))


def _as_matching_arrays(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    if actual.shape != predicted.shape:
        raise ValueError("actual and predicted must have matching shapes")
    if actual.size == 0:
        raise ValueError("metrics require at least one observation")
    if not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("metrics require finite values")
    return actual, predicted

def mape(actual, predicted):
    actual, predicted = _as_matching_arrays(actual, predicted)
    nonzero = actual != 0
    if not nonzero.any():
        raise ValueError("MAPE is undefined when every actual value is zero")
    return float(np.mean(np.abs((actual[nonzero] - predicted[nonzero]) / actual[nonzero])) * 100)

def r2(actual, predicted):
    actual, predicted = _as_matching_arrays(actual, predicted)
    ss_res = np.sum(np.square(actual - predicted))
    ss_tot = np.sum(np.square(actual - np.mean(actual)))
    if ss_tot == 0:
        return 1.0 if ss_res == 0 else 0.0
    return float(1 - ss_res / ss_tot)
