from dataclasses import asdict

from django.db import transaction
from django.utils import timezone

from apps.junctions.models import JunctionState
from apps.controllers.models import Controller, ControllerCommand
from apps.audit.models import AuditLog

from .signal_state_machine import (
    NORTH_SOUTH,
    EAST_WEST,
    ALL_RED,
)

from .safety_validator import validate_signal_configuration

from .scheduling_engine import (
    make_scheduling_decision,
    SchedulingError,
)

from .queue_service import get_waiting_vehicles

from .transition_coordinator import (
    request_transition,
    ConcurrencyConflict,
)


MIN_GREEN_SECONDS = 10


PHASE_TARGETS = {
    "NS": NORTH_SOUTH,
    "EW": EAST_WEST,
}


def get_current_phase(signals):

    validate_signal_configuration(signals)

    if signals == NORTH_SOUTH:
        return "NS"

    if signals == EAST_WEST:
        return "EW"

    if signals == ALL_RED:
        return None

    raise SchedulingError(
        "No stable GREEN or ALL_RED phase."
    )


@transaction.atomic
def process_scheduling_decision(junction_id):

    state = JunctionState.objects.select_related(
        "junction"
    ).get(
        junction_id=junction_id,
    )

    if not state.junction.is_active:
        return None

    if state.mode != "AUTOMATIC":
        return None

    if state.transition_phase != "IDLE":
        return None

    if state.desired_signals != state.actual_signals:
        return None

    controller = Controller.objects.filter(
        junction_id=junction_id,
        status="ONLINE",
    ).first()

    if controller is None:
        return None

    if ControllerCommand.objects.filter(
        controller=controller,
        status="PENDING",
    ).exists():
        return None

    current_phase = get_current_phase(
        state.actual_signals
    )

    now = timezone.now()

    vehicles = get_waiting_vehicles(
        junction_id=junction_id,
        now=now,
    )

    if not vehicles:
        return None

    # Emergency arbitration is implemented separately.
    if any(
        vehicle.vehicle_type == "EMERGENCY"
        for vehicle in vehicles
    ):
        return None

    decision = make_scheduling_decision(
        vehicles,
        current_phase=current_phase,
    )

    if decision.selected_phase is None:
        return None

    if decision.selected_phase == current_phase:
        return None

    # Prevent rapid switching between normal GREEN phases.
    if current_phase is not None:

        last_green_ack = ControllerCommand.objects.filter(
            controller=controller,
            status="ACK",
            desired_state=state.actual_signals,
            acknowledged_at__isnull=False,
        ).order_by(
            "-acknowledged_at",
            "-pk",
        ).first()

        green_started_at = (
            last_green_ack.acknowledged_at
            if last_green_ack is not None
            else state.updated_at
        )

        green_duration = (
            now - green_started_at
        ).total_seconds()

        if green_duration < MIN_GREEN_SECONDS:
            return None

    target = PHASE_TARGETS[
        decision.selected_phase
    ].copy()

    # Reserve the state version before requesting a transition.
    reserved = JunctionState.objects.filter(
        pk=state.pk,
        version=state.version,
        mode="AUTOMATIC",
        transition_phase="IDLE",
    ).update(
        version=state.version + 1,
    )

    if reserved != 1:
        raise ConcurrencyConflict(
            "Scheduling state changed concurrently."
        )

    command = request_transition(
        junction_id=junction_id,
        target=target,
    )

    AuditLog.objects.create(
        junction_id=junction_id,
        event_type="SCHEDULING_DECISION",
        source="SCHEDULER",
        severity="INFO",
        description="Automatic phase transition selected.",
        payload={
            "command_id": str(command.command_id),
            "current_phase": current_phase,
            "selected_phase": decision.selected_phase,
            "reason": decision.reason,
            "ns_score": asdict(decision.ns_score),
            "ew_score": asdict(decision.ew_score),
            "waiting_vehicles": len(vehicles),
            "state_version": command.state_version,
        },
    )

    return command
