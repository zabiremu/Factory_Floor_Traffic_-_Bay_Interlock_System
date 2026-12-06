from django.db import transaction

from apps.junctions.models import JunctionState
from apps.controllers.models import Controller, ControllerCommand

from .queue_service import get_waiting_vehicles

from .emergency_engine import select_emergency_vehicle

from .scheduling_service import (
    get_current_phase,
    PHASE_TARGETS,
)

from .transition_coordinator import (
    request_transition,
    apply_state_changes,
    create_audit_log,
    ConcurrencyConflict,
    ControllerUnavailable,
)


class ManualOverrideError(Exception):
    pass


def validate_operator(actor):

    if (
        actor is None
        or not actor.is_authenticated
        or not actor.is_active
        or not actor.is_staff
        or actor.username == "controller_simulator"
    ):
        raise ManualOverrideError(
            "Authorized operator required."
        )


def validate_reason(reason):

    if not isinstance(reason, str):
        raise ManualOverrideError(
            "A valid reason is required."
        )

    reason = reason.strip()

    if not reason:
        raise ManualOverrideError(
            "A reason is required."
        )

    if len(reason) > 255:
        raise ManualOverrideError(
            "Reason must not exceed 255 characters."
        )

    return reason


def validate_operational_state(
    state,
    expected_version,
):

    if not state.junction.is_active:
        raise ManualOverrideError(
            "Junction is inactive."
        )

    if state.version != expected_version:
        raise ConcurrencyConflict(
            "Stale junction version. Reload and retry."
        )

    if state.mode not in {
        "AUTOMATIC",
        "MANUAL",
    }:
        raise ManualOverrideError(
            f"Manual operation blocked in {state.mode} mode."
        )

    if state.transition_phase != "IDLE":
        raise ManualOverrideError(
            "A signal transition is already in progress."
        )

    if state.desired_signals != state.actual_signals:
        raise ManualOverrideError(
            "Desired and actual signals do not match."
        )

    controller = Controller.objects.filter(
        junction_id=state.junction_id,
        status="ONLINE",
    ).first()

    if controller is None:
        raise ControllerUnavailable(
            "Controller is not ONLINE."
        )

    if ControllerCommand.objects.filter(
        controller=controller,
        status="PENDING",
    ).exists():
        raise ManualOverrideError(
            "A controller command is already pending."
        )

    vehicles = get_waiting_vehicles(
        junction_id=state.junction_id,
    )

    if select_emergency_vehicle(vehicles) is not None:
        raise ManualOverrideError(
            "Emergency vehicle has priority."
        )

    return controller


@transaction.atomic
def request_manual_override(
    junction_id,
    target_phase,
    expected_version,
    actor,
    reason,
):

    validate_operator(actor)

    reason = validate_reason(reason)

    if target_phase not in PHASE_TARGETS:
        raise ManualOverrideError(
            "Target phase must be NS or EW."
        )

    state = JunctionState.objects.select_related(
        "junction"
    ).get(
        junction_id=junction_id,
    )

    validate_operational_state(
        state,
        expected_version,
    )

    current_phase = get_current_phase(
        state.actual_signals
    )

    previous_mode = state.mode

    # Reserve the state version and activate MANUAL mode.
    state = apply_state_changes(
        state,
        {
            "mode": "MANUAL",
        },
    )

    command = None

    if target_phase != current_phase:

        target = PHASE_TARGETS[
            target_phase
        ].copy()

        command = request_transition(
            junction_id=junction_id,
            target=target,
        )

        state.refresh_from_db()

    create_audit_log(
        state=state,
        event_type="MANUAL_OVERRIDE_REQUESTED",
        description=reason,
        payload={
            "operator_id": actor.pk,
            "operator_username": actor.username,
            "previous_mode": previous_mode,
            "mode": state.mode,
            "previous_phase": current_phase,
            "requested_phase": target_phase,
            "command_id": (
                str(command.command_id)
                if command is not None
                else None
            ),
            "version": state.version,
        },
    )

    return {
        "status": (
            "TRANSITION_REQUESTED"
            if command is not None
            else "MANUAL_MODE_ACTIVATED"
        ),
        "junction_id": junction_id,
        "mode": state.mode,
        "requested_phase": target_phase,
        "transition_phase": state.transition_phase,
        "desired_signals": state.desired_signals,
        "actual_signals": state.actual_signals,
        "command_id": (
            str(command.command_id)
            if command is not None
            else None
        ),
        "version": state.version,
    }


@transaction.atomic
def return_to_automatic(
    junction_id,
    expected_version,
    actor,
    reason,
):

    validate_operator(actor)

    reason = validate_reason(reason)

    state = JunctionState.objects.select_related(
        "junction"
    ).get(
        junction_id=junction_id,
    )

    validate_operational_state(
        state,
        expected_version,
    )

    get_current_phase(
        state.actual_signals
    )

    if state.mode == "AUTOMATIC":

        return {
            "status": "ALREADY_AUTOMATIC",
            "junction_id": junction_id,
            "mode": state.mode,
            "version": state.version,
        }

    state = apply_state_changes(
        state,
        {
            "mode": "AUTOMATIC",
        },
    )

    create_audit_log(
        state=state,
        event_type="AUTOMATIC_MODE_RESTORED",
        description=reason,
        payload={
            "operator_id": actor.pk,
            "operator_username": actor.username,
            "previous_mode": "MANUAL",
            "mode": state.mode,
            "version": state.version,
        },
    )

    return {
        "status": "AUTOMATIC_MODE_RESTORED",
        "junction_id": junction_id,
        "mode": state.mode,
        "desired_signals": state.desired_signals,
        "actual_signals": state.actual_signals,
        "version": state.version,
    }
