"""Fuel load state shared across every stint in a race."""

from math import isfinite

from api.models.simulation.fuel_model import get_fuel_effect_per_kg

FUEL_EFFECT_PER_KG = get_fuel_effect_per_kg()
FUEL_BURN_PER_LAP_KG = 1.8
RACE_STARTING_FUEL_KG = 110.0


class FuelState:
    def __init__(self, starting_fuel: float, fuel_burn_per_lap: float):
        starting_fuel = float(starting_fuel)
        fuel_burn_per_lap = float(fuel_burn_per_lap)
        if not isfinite(starting_fuel) or starting_fuel < 0:
            raise ValueError("starting_fuel must be a finite, non-negative mass")
        if not isfinite(fuel_burn_per_lap) or fuel_burn_per_lap < 0:
            raise ValueError("fuel_burn_per_lap must be a finite, non-negative mass")

        self.current_fuel = starting_fuel
        self.fuel_burn_per_lap = fuel_burn_per_lap

    def get_fuel_correction(self) -> float:
        return self.current_fuel * FUEL_EFFECT_PER_KG

    def burn_fuel(self) -> None:
        self.current_fuel = max(
            0.0,
            self.current_fuel - self.fuel_burn_per_lap,
        )

    # Preserve the original public method names for existing callers.
    getFuelCorrection = get_fuel_correction
    burnFuel = burn_fuel
