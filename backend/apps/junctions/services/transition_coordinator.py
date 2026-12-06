from django.db import transaction
from django.utils import timezone

from apps.junctions.models import JunctionState
from apps.controllers.models import Controller, ControllerCommand
from apps.audit.models import AuditLog

from .signal_state_machine import (
    start_transition,
    advance_transition,
    acknowledge_transition,
)

from .safety_validator import validate_signal_configuration


class ConcurrencyConflict(Exception):
    pass


class ControllerUnavailable(Exception):
    pass


class TransitionCoordinatorError(Exception):
    pass


def apply_state_changes(state, changes):
    updated = JunctionState.objects.filter(
        pk=state.pk,
        version=state.version,
    ).update(
        **changes,
        version=state.version + 1,
        updated_at=timezone.now(),
    )

    if updated != 1:
        raise ConcurrencyConflict(
            "Junction state changed. Reload and retry."
        )

    state.refresh_from_db()
    return state


def get_online_controller(junction_id):
    controller = Controller.objects.filter(
        junction_id=junction_id,
    ).first()

    if controller is None:
        raise ControllerUnavailable(
            "No controller assigned to this junction."
        )

    if controller.status != Controller.Status.ONLINE:
        raise ControllerUnavailable(
            "Controller is not ONLINE."
        )

    return controller


def create_controller_command(state, controller):
    validate_signal_configuration(state.desired_signals)

    return ControllerCommand.objects.create(
        controller=controller,
        command_type="SET_SIGNALS",
        desired_state=state.desired_signals.copy(),
        state_version=state.version,
        status=ControllerCommand.CommandStatus.PENDING,
    )


def create_audit_log(
    state,
    event_type,
    description,
    payload=None,
    severity=AuditLog.Severity.INFO,
):
    return AuditLog.objects.create(
        junction_id=state.junction_id,
        event_type=event_type,
        source="TRANSITION_COORDINATOR",
        severity=severity,
        description=description,
        payload=payload or {},
    )


@transaction.atomic
def request_transition(junction_id, target=None):
    state = JunctionState.objects.select_related(
        "junction"
    ).get(junction_id=junction_id)

    if not state.junction.is_active:
        raise TransitionCoordinatorError(
            "Junction is inactive."
        )

    controller = get_online_controller(junction_id)

    if ControllerCommand.objects.filter(
        controller=controller,
        status=ControllerCommand.CommandStatus.PENDING,
    ).exists():
        raise TransitionCoordinatorError(
            "A controller command is already pending."
        )

    changes = start_transition(state, target=target)
    state = apply_state_changes(state, changes)

    command = create_controller_command(state, controller)

    create_audit_log(
        state=state,
        event_type="TRANSITION_STARTED",
        description="Safe signal transition requested.",
        payload={
            "command_id": str(command.command_id),
            "version": state.version,
            "phase": state.transition_phase,
            "desired_signals": state.desired_signals,
            "target": state.transition_target,
        },
    )

    return command


@transaction.atomic
def process_transition_tick(junction_id):
    state = JunctionState.objects.select_related(
        "junction"
    ).get(junction_id=junction_id)

    if state.mode in {"DEGRADED", "FAIL_SAFE"}:
        return None

    if not state.junction.is_active:
        raise TransitionCoordinatorError(
            "Junction is inactive."
        )

    if state.transition_phase == "IDLE":
        return None

    if state.transition_deadline is None:
        return None

    now = timezone.now()

    if now < state.transition_deadline:
        return None

    controller = get_online_controller(junction_id)

    if ControllerCommand.objects.filter(
        controller=controller,
        status=ControllerCommand.CommandStatus.PENDING,
    ).exists():
        return None

    changes = advance_transition(state, now=now)
    state = apply_state_changes(state, changes)

    command = create_controller_command(state, controller)

    create_audit_log(
        state=state,
        event_type="TRANSITION_ADVANCED",
        description="Signal transition advanced.",
        payload={
            "command_id": str(command.command_id),
            "version": state.version,
            "phase": state.transition_phase,
            "desired_signals": state.desired_signals,
        },
    )

    return command


@transaction.atomic
def process_controller_ack(
    controller_id,
    command_id,
    confirmed_signals,
):
    """Process a valid, timely controller acknowledgement."""

    from datetime import timedelta

    from .safety_validator import SignalSafetyError

    from .fault_handler import (
        COMMAND_TIMEOUT_SECONDS,
        process_controller_nack,
        process_command_timeout,
        process_controller_offline,
    )

    command = ControllerCommand.objects.select_related(
        "controller"
    ).get(
        command_id=command_id,
        controller_id=controller_id,
    )

    if command.status == ControllerCommand.CommandStatus.ACK:
        return {
            "status": "DUPLICATE_ACK",
            "command_id": str(command.command_id),
        }

    if command.status != ControllerCommand.CommandStatus.PENDING:
        return {
            "status": "ACK_REJECTED",
            "command_id": str(command.command_id),
            "command_status": command.status,
            "reason": "Command is no longer pending.",
        }

    state = JunctionState.objects.select_related(
        "junction"
    ).get(
        junction_id=command.controller.junction_id,
    )

    if not state.junction.is_active:
        raise TransitionCoordinatorError(
            "Junction is inactive."
        )

    now = timezone.now()

    deadline = command.sent_at + timedelta(
        seconds=COMMAND_TIMEOUT_SECONDS
    )

    if now >= deadline:
        return process_command_timeout(
            controller_id=controller_id,
            command_id=command_id,
        )

    if command.controller.status == "OFFLINE":
        return process_controller_offline(
            controller_id=controller_id,
            command_id=command_id,
        )

    if command.controller.status != "ONLINE":
        raise ControllerUnavailable(
            "Controller is not ONLINE."
        )

    if command.state_version != state.version:
        raise ConcurrencyConflict(
            "Stale controller acknowledgement."
        )

    try:
        validate_signal_configuration(
            confirmed_signals
        )

    except SignalSafetyError as exc:
        return process_controller_nack(
            controller_id=controller_id,
            command_id=command_id,
            reason=f"Unsafe ACK configuration: {exc}",
        )

    if confirmed_signals != command.desired_state:
        return process_controller_nack(
            controller_id=controller_id,
            command_id=command_id,
            reason="ACK does not match command state.",
        )

    changes = acknowledge_transition(
        state,
        confirmed_signals,
        now,
    )

    state = apply_state_changes(
        state,
        changes,
    )

    updated = ControllerCommand.objects.filter(
        pk=command.pk,
        status=ControllerCommand.CommandStatus.PENDING,
    ).update(
        status=ControllerCommand.CommandStatus.ACK,
        acknowledged_at=now,
        response_message="Controller acknowledged command.",
    )

    if updated != 1:
        raise ConcurrencyConflict(
            "Command status changed concurrently."
        )

    Controller.objects.filter(
        pk=command.controller_id,
    ).update(
        last_ack_at=now,
        updated_at=now,
    )

    create_audit_log(
        state=state,
        event_type="CONTROLLER_ACK",
        description="Controller confirmed signal state.",
        payload={
            "command_id": str(command.command_id),
            "version": state.version,
            "phase": state.transition_phase,
            "actual_signals": state.actual_signals,
        },
    )

    return {
        "status": "ACK",
        "command_id": str(command.command_id),
        "phase": state.transition_phase,
        "version": state.version,
    }

