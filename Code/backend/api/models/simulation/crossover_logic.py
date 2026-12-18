SLICK_COMPOUNDS = [
    "SOFT",
    "MEDIUM",
    "HARD"
]

WET_COMPOUNDS = [
    "INTERMEDIATE",
    "WET"
]


def should_pit_for_weather(
    current_compound,
    current_weather
):

    return (
        current_weather == "MIXED" and current_compound in SLICK_COMPOUNDS
    ) or (
        current_weather == "WET" and current_compound not in WET_COMPOUNDS
    ) or (current_weather == "DRY" and current_compound in WET_COMPOUNDS)


def get_recommended_compound(
    weather_state,
    laps_remaining=None
):
    """
    Returns the recommended tyre compound based on weather.
    laps_remaining is currently unused but is accepted so future
    strategy logic can choose Soft/Medium/Hard based on race distance.
    """

    # Full wet
    if weather_state == "WET":
        return "WET"

    # Intermediate conditions
    if weather_state == "MIXED":
        return "INTERMEDIATE"

    # Dry conditions
    if weather_state == "DRY":

        if laps_remaining is None:
            return "MEDIUM"

        if laps_remaining <= 12:
            return "SOFT"

        elif laps_remaining <= 30:
            return "MEDIUM"

        else:
            return "HARD"

    return "MEDIUM"


# TESTING

if __name__ == "__main__":

    print("\nCROSSOVER LOGIC TESTS\n")

    print(
        "SOFT in WET:",
        should_pit_for_weather(
            "SOFT",
            "WET"
        )
    )

    print(
        "WET in DRY:",
        should_pit_for_weather(
            "WET",
            "DRY"
        )
    )

    print(
        "INTERMEDIATE in MIXED:",
        should_pit_for_weather(
            "INTERMEDIATE",
            "MIXED"
        )
    )

    print(
        "Recommended for DRY:",
        get_recommended_compound(
            "DRY"
        )
    )

    print(
        "Recommended for MIXED:",
        get_recommended_compound(
            "MIXED"
        )
    )

    print(
        "Recommended for WET:",
        get_recommended_compound(
            "WET"
        )
    )
