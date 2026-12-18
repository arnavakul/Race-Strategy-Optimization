"""CLI-compatible wrapper for the project-wide fuel calibration."""

from api.models.calibration.build_fuel_model import estimate_fuel_model


def estimate():
    return estimate_fuel_model()


if __name__ == "__main__":
    print(estimate())
