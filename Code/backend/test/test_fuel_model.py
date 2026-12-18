import numpy as np
import pandas as pd
import pytest
from api.features.fuel_correction import (
    add_fuel_corrected_lap_time,
    add_lap_time_features,
)
from api.models.calibration.build_fuel_model import _estimate_race_slope
from api.models.simulation import stint_simulator, strategy_simulation
from api.models.simulation.fuel_state import FUEL_EFFECT_PER_KG, FuelState
from api.models.simulation.lap_time_engine import compute_lap_time
from api.models.simulation.race_state import RaceState


def test_fuel_correction_falls_by_burned_mass():
    fuel = FuelState(starting_fuel=100, fuel_burn_per_lap=1.8)
    first = fuel.get_fuel_correction()
    fuel.burn_fuel()
    assert fuel.current_fuel == pytest.approx(98.2)
    assert first - fuel.get_fuel_correction() == pytest.approx(1.8 * FUEL_EFFECT_PER_KG)


def test_historical_fuel_correction_adds_back_later_lap_fuel_relief():
    laps = pd.DataFrame(
        {"LapNumber": [1, 2], "LapTimeSeconds": [90.0, 89.0]}
    )
    corrected = add_fuel_corrected_lap_time(
        laps,
        fuel_effect_per_kg=0.03,
        fuel_burn_per_lap_kg=2.0,
    )
    assert corrected["FuelCorrectedLapTime"].tolist() == pytest.approx([90.0, 89.06])
    assert laps.columns.tolist() == ["LapNumber", "LapTimeSeconds"]


def test_derived_lap_features_are_rebuilt_from_corrected_times():
    laps = pd.DataFrame(
        {
            "Driver": ["A", "A", "B"],
            "Stint": [1, 1, 1],
            "LapNumber": [1, 2, 1],
            "LapTimeSeconds": [90.0, 89.0, 90.5],
        }
    )
    features = add_lap_time_features(
        laps, fuel_effect_per_kg=0.03, fuel_burn_per_lap_kg=2.0
    )
    assert features["FuelCorrectedLapTime"].tolist() == pytest.approx(
        [90.0, 89.06, 90.5]
    )
    assert features["NormalizedLapTime"].tolist() == pytest.approx(
        [0.94, 0.0, 1.44]
    )
    assert features["DeltaLapTime"].tolist() == pytest.approx([0.0, -0.94, 0.0])


@pytest.mark.parametrize("starting,burn", [(-1, 1), (10, -1), (float("nan"), 1)])
def test_fuel_state_rejects_invalid_masses(starting, burn):
    with pytest.raises(ValueError):
        FuelState(starting_fuel=starting, fuel_burn_per_lap=burn)


def test_calibration_separates_fuel_trend_from_tyre_age():
    rows = []
    for driver_index in range(10):
        stint_length = 17 + driver_index
        for race_lap in range(1, 61):
            tyre_age = (race_lap - 1) % stint_length + 1
            lap_time = (
                89.0 + driver_index * 0.2
                - 0.05 * race_lap
                + 0.03 * tyre_age
                + 0.001 * tyre_age**2
            )
            rows.append(
                {
                    "LapNumber": race_lap,
                    "LapTimeSeconds": lap_time,
                    "TyreLife": tyre_age,
                    "Compound": "HARD",
                    "Stint": (race_lap - 1) // stint_length + 1,
                    "Driver": f"D{driver_index}",
                    "IsAccurate": True,
                }
            )
    assert _estimate_race_slope(pd.DataFrame(rows)) == pytest.approx(-0.05)


def test_calibration_rejects_one_stint_due_to_collinearity():
    laps = pd.DataFrame(
        {
            "LapNumber": range(1, 41),
            "LapTimeSeconds": np.linspace(90, 89, 40),
            "TyreLife": range(1, 41),
            "Compound": "HARD",
            "Stint": 1,
        }
    )
    laps["Driver"] = "ONE"
    assert _estimate_race_slope(laps) is None


def test_stint_simulation_keeps_fuel_state_across_pit_stops(monkeypatch):
    monkeypatch.setattr(
        stint_simulator,
        "get_track_parameters",
        lambda track: {"warmup_penalty": {"MEDIUM": 0.0}},
    )
    monkeypatch.setattr(
        stint_simulator,
        "should_pit",
        lambda **kwargs: {"pit": False, "reason": ""},
    )
    monkeypatch.setattr(
        stint_simulator,
        "compute_lap_time",
        lambda **kwargs: {"lap_time": 90.0},
    )

    state = RaceState()
    state.register_compound_usage("MEDIUM")
    fuel = FuelState(starting_fuel=100, fuel_burn_per_lap=1.8)
    lap_data = []
    for race_lap in range(2):
        result = stint_simulator.simulate_stint(
            track="test",
            stint_laps=1,
            race_laps=2,
            weather_timeline=["DRY", "DRY"],
            race_state=state,
            starting_lap=race_lap,
            fuel_state=fuel,
        )
        lap_data.extend(result["laps"])

    assert [lap["fuel_load"] for lap in lap_data] == pytest.approx([100, 98.2])


def test_full_strategy_uses_one_fuel_load_across_all_stints(monkeypatch):
    observed_fuel = []
    monkeypatch.setattr(
        strategy_simulation,
        "generate_weather_timeline",
        lambda laps: ["DRY"] * laps,
    )
    monkeypatch.setattr(strategy_simulation, "get_pitstop_time", lambda **kwargs: 20.0)
    monkeypatch.setattr(
        stint_simulator,
        "get_track_parameters",
        lambda track: {
            "warmup_penalty": {"MEDIUM": 0.0, "HARD": 0.0}
        },
    )
    monkeypatch.setattr(
        stint_simulator,
        "should_pit",
        lambda **kwargs: {"pit": False, "reason": ""},
    )

    def fake_lap_time(**kwargs):
        observed_fuel.append(kwargs["fuel_correction"])
        return {"lap_time": 90.0}

    monkeypatch.setattr(stint_simulator, "compute_lap_time", fake_lap_time)

    result = strategy_simulation.simulate_strategy(
        {"track": "test", "total_laps": 4},
        [("MEDIUM", 2), ("HARD", 2)],
    )

    expected_masses = [110.0, 108.2, 106.4, 104.6]
    assert observed_fuel == pytest.approx(
        [mass * FUEL_EFFECT_PER_KG for mass in expected_masses]
    )
    assert len(result["laps"]) == 4


@pytest.mark.parametrize("compound", ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"])
@pytest.mark.parametrize("tyre_age", [0, 5, 15, 35])
def test_lap_time_model_returns_finite_values_for_compounds(compound, tyre_age):
    result = compute_lap_time(
        track="bahrain_2024",
        compound=compound,
        tyre_age=tyre_age,
        fuel_correction=110 * FUEL_EFFECT_PER_KG,
        current_lap=20,
        total_laps=57,
        driver="VER",
        team="Red Bull Racing",
        race_year=2024,
        include_stochastic=False,
    )
    assert np.isfinite(result["lap_time"])
