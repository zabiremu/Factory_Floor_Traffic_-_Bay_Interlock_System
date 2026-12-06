
from datetime import timedelta

from .safety_validator import validate_signal_configuration


YELLOW_DURATION = 5
ALL_RED_DURATION = 2

NORTH_SOUTH = {
    "NORTH": "GREEN",
    "SOUTH": "GREEN",
    "EAST": "RED",
    "WEST": "RED",
}

EAST_WEST = {
    "NORTH": "RED",
    "SOUTH": "RED",
    "EAST": "GREEN",
    "WEST": "GREEN",
}

ALL_RED = {
    "NORTH": "RED",
    "SOUTH": "RED",
    "EAST": "RED",
    "WEST": "RED",
}


class SignalStateMachineError(Exception):
    """Raised when a signal transition is invalid."""


def get_opposite_green_state(current_signals):
    validate_signal_configuration(current_signals)

    if current_signals == NORTH_SOUTH:
        return EAST_WEST.copy()

    if current_signals == EAST_WEST:
        return NORTH_SOUTH.copy()

    raise SignalStateMachineError(
        "Current signals must contain one GREEN direction pair."
    )


def validate_green_target(target):
    validate_signal_configuration(target)

    if target not in (NORTH_SOUTH, EAST_WEST):
        raise SignalStateMachineError(
            "Target must contain exactly one GREEN direction pair."
        )


def ensure_operational(state):
    if state.mode in ("DEGRADED", "FAIL_SAFE"):
        raise SignalStateMachineError(
            "Junction is not in an operational mode."
        )


def start_transition(state, target=None):
    """Prepare a transition without performing database writes."""

    ensure_operational(state)

    if state.transition_phase != "IDLE":
        raise SignalStateMachineError(
            "A transition is already in progress."
        )

    if state.desired_signals != state.actual_signals:
        raise SignalStateMachineError(
            "Desired and actual signals do not match."
        )

    current = state.actual_signals
    validate_signal_configuration(current)

    if target is None:
        target = get_opposite_green_state(current)

    validate_green_target(target)

    if current == target:
        raise SignalStateMachineError(
            "Requested phase is already GREEN."
        )

    if current == ALL_RED:
        return {
            "desired_signals": ALL_RED.copy(),
            "transition_phase": "ALL_RED",
            "transition_target": target.copy(),
            "transition_started_at": None,
            "transition_deadline": None,
        }

    if current not in (NORTH_SOUTH, EAST_WEST):
        raise SignalStateMachineError(
            "Invalid starting signal configuration."
        )

    yellow_signals = {
        direction: "YELLOW" if signal == "GREEN" else "RED"
        for direction, signal in current.items()
    }

    validate_signal_configuration(yellow_signals)

    return {
        "desired_signals": yellow_signals,
        "transition_phase": "YELLOW",
        "transition_target": target.copy(),
        "transition_started_at": None,
        "transition_deadline": None,
    }


def acknowledge_transition(state, confirmed_signals, now):
    """Process an already authenticated and correlated ACK."""

    ensure_operational(state)

    validate_signal_configuration(confirmed_signals)

    if confirmed_signals != state.desired_signals:
        raise SignalStateMachineError(
            "Controller state does not match desired state."
        )

    if state.transition_deadline is not None:
        raise SignalStateMachineError(
            "Current transition phase has already been acknowledged."
        )

    phase = state.transition_phase

    if phase == "YELLOW":
        if "YELLOW" not in confirmed_signals.values():
            raise SignalStateMachineError(
                "Expected YELLOW confirmation."
            )

        return {
            "actual_signals": confirmed_signals.copy(),
            "transition_started_at": now,
            "transition_deadline": now + timedelta(
                seconds=YELLOW_DURATION
            ),
        }

    if phase == "ALL_RED":
        if confirmed_signals != ALL_RED:
            raise SignalStateMachineError(
                "Expected ALL_RED confirmation."
            )

        return {
            "actual_signals": confirmed_signals.copy(),
            "transition_started_at": now,
            "transition_deadline": now + timedelta(
                seconds=ALL_RED_DURATION
            ),
        }

    if phase == "GREEN_PENDING":
        validate_green_target(state.transition_target)

        if confirmed_signals != state.transition_target:
            raise SignalStateMachineError(
                "GREEN confirmation does not match target."
            )

        return {
            "actual_signals": confirmed_signals.copy(),
            "transition_phase": "IDLE",
            "transition_target": None,
            "transition_started_at": None,
            "transition_deadline": None,
        }

    raise SignalStateMachineError(
        "No transition is awaiting acknowledgement."
    )


def advance_transition(state, now):
    """Advance a confirmed phase after its clearance period."""

    ensure_operational(state)

    if state.transition_deadline is None:
        raise SignalStateMachineError(
            "Controller acknowledgement is required."
        )

    if now < state.transition_deadline:
        raise SignalStateMachineError(
            "Clearance period has not completed."
        )

    if state.actual_signals != state.desired_signals:
        raise SignalStateMachineError(
            "Actual state does not match desired state."
        )

    validate_signal_configuration(state.actual_signals)
    validate_green_target(state.transition_target)

    if state.transition_phase == "YELLOW":
        if "YELLOW" not in state.actual_signals.values():
            raise SignalStateMachineError(
                "Actual signals are not YELLOW."
            )

        return {
            "desired_signals": ALL_RED.copy(),
            "transition_phase": "ALL_RED",
            "transition_started_at": None,
            "transition_deadline": None,
        }

    if state.transition_phase == "ALL_RED":
        if state.actual_signals != ALL_RED:
            raise SignalStateMachineError(
                "Actual signals are not ALL_RED."
            )

        return {
            "desired_signals": state.transition_target.copy(),
            "transition_phase": "GREEN_PENDING",
            "transition_started_at": None,
            "transition_deadline": None,
        }

    raise SignalStateMachineError(
        "Transition cannot be advanced."
    )
