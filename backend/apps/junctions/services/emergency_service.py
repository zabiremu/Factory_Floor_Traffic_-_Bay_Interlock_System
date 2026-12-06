from dataclasses import asdict

from django.db import transaction

from apps.junctions.models import JunctionState
from apps.controllers.models import Controller, ControllerCommand

from .emergency_engine import select_emergency_vehicle
from .queue_service import get_waiting_vehicles

from .scheduling_service import (
    get_current_phase,
    PHASE_TARGETS,
)

from .transition_coordinator import (
    request_transition,
    apply_state_changes,
    create_audit_log,
)


@transaction.atomic
def process_emergency_preemption(junction_id):

    state = JunctionState.objects.select_related(
        "junction"
    ).get(
        junction_id=junction_id,
    )

    if not state.junction.is_active:
        return None

    if state.mode in {"DEGRADED", "FAIL_SAFE"}:
        return None

    if state.mode not in {
        "AUTOMATIC",
        "MANUAL",
        "EMERGENCY",
    }:
        return None

    controller = Controller.objects.filter(
        junction_id=junction_id,
        status="ONLINE",
    ).first()

    if controller is None:
        return None

    # Never interrupt an outstanding controller command.
    if ControllerCommand.objects.filter(
        controller=controller,
        status="PENDING",
    ).exists():
        return None

    # Finish the current safe transition before preemption.
    if state.transition_phase != "IDLE":
        return None

    if state.desired_signals != state.actual_signals:
        return None

    current_phase = get_current_phase(
        state.actual_signals
    )

    vehicles = get_waiting_vehicles(
        junction_id=junction_id,
    )

    decision = select_emergency_vehicle(
        vehicles
    )

    if decision is None:

        if state.mode == "EMERGENCY":

            state = apply_state_changes(
                state,
                {
                    "mode": "AUTOMATIC",
                },
            )

            create_audit_log(
                state=state,
                event_type="EMERGENCY_CLEARED",
                description=(
                    "All emergency vehicles cleared. "
                    "Automatic scheduling restored."
                ),
                payload={
                    "mode": state.mode,
                    "version": state.version,
                },
            )

        return None

    if state.mode != "EMERGENCY":

        previous_mode = state.mode

        state = apply_state_changes(
            state,
            {
                "mode": "EMERGENCY",
            },
        )

        create_audit_log(
            state=state,
            event_type="EMERGENCY_MODE_ACTIVATED",
            description="Emergency priority activated.",
            payload={
                "previous_mode": previous_mode,
                "mode": state.mode,
                "decision": asdict(decision),
                "version": state.version,
            },
        )

    # Emergency vehicle already has a GREEN direction.
    if decision.selected_phase == current_phase:
        return None

    # Reserve the version before issuing a transition.
    state = apply_state_changes(
        state,
        {},
    )

    target = PHASE_TARGETS[
        decision.selected_phase
    ].copy()

    # Intentionally bypass normal minimum GREEN duration.
    # Mandatory YELLOW and ALL_RED are still enforced.
    command = request_transition(
        junction_id=junction_id,
        target=target,
    )

    create_audit_log(
        state=state,
        event_type="EMERGENCY_PREEMPTION",
        description=(
            "Safe emergency signal transition requested."
        ),
        payload={
            "command_id": str(command.command_id),
            "current_phase": current_phase,
            "decision": asdict(decision),
            "state_version": command.state_version,
        },
    )

    return command
