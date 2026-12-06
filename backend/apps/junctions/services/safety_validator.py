
VALID_DIRECTIONS = {"NORTH", "SOUTH", "EAST", "WEST"}

VALID_SIGNAL_STATES = {"RED", "YELLOW", "GREEN"}

DIRECTION_PAIRS = (
    ("NORTH", "SOUTH"),
    ("EAST", "WEST"),
)


class SignalSafetyError(Exception):
    """Raised when a signal configuration violates safety rules."""


def validate_signal_configuration(signals):
    """Validate a complete signal configuration."""

    if not isinstance(signals, dict):
        raise SignalSafetyError(
            "Signals must be a dictionary."
        )

    if set(signals.keys()) != VALID_DIRECTIONS:
        raise SignalSafetyError(
            "Signals must contain exactly NORTH, SOUTH, EAST and WEST."
        )

    for direction, state in signals.items():
        if (
            not isinstance(state, str)
            or state not in VALID_SIGNAL_STATES
        ):
            raise SignalSafetyError(
                f"Invalid signal state for {direction}: {state}"
            )

    for first, second in DIRECTION_PAIRS:
        if signals[first] != signals[second]:
            raise SignalSafetyError(
                f"{first} and {second} must have matching states."
            )

    north_south_active = signals["NORTH"] != "RED"
    east_west_active = signals["EAST"] != "RED"

    if north_south_active and east_west_active:
        raise SignalSafetyError(
            "CONFLICT: Both direction pairs cannot be active simultaneously."
        )

    return True
