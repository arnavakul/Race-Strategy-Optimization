from api.models.simulation.fuel_state import RACE_STARTING_FUEL_KG

# rival driver sim

def create_rival_driver(
    name,
    team,
    pace_offset,
    strategy
):
    return {
        "name": name,
        
        "team":team,
        
        "fuel_load": RACE_STARTING_FUEL_KG,
        
        "pace_offset": pace_offset,
        
        "strategy": strategy,
        
        "current_stint": 0,

        "current_compound": strategy[0][0],

        "current_tyre_age": 0,

        "pitstops": 0,

        "total_time": 0.0,

        "finished": False
    }
