from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.junctions.models import JunctionState
from apps.controllers.models import (
    Controller,
    ControllerCommand,
)
from apps.audit.models import AuditLog

from .signal_state_machine import ALL_RED

from .transition_coordinator import (
    apply_state_changes,
    create_audit_log,
    ConcurrencyConflict,
)


COMMAND_TIMEOUT_SECONDS = 10

FAULT_STATUSES = {
    "NACK",
    "OFFLINE",
    "TIMEOUT",
}


class FaultHandlingError(Exception):
    """Raised when a controller fault cannot be processed."""


@transaction.atomic
def process_controller_fault(
    controller_id,
    command_id,
    fault_type,
    reason="",
):
    """Persist a controller fault and inhibit unsafe transitions."""

    if fault_type not in FAULT_STATUSES:
        raise FaultHandlingError(
            "Unsupported controller fault type."
        )

    command = ControllerCommand.objects.select_related(
        "controller"
    ).get(
        command_id=command_id,
        controller_id=controller_id,
    )

    if command.status == fault_type:
        return {
            "status": "DUPLICATE_FAULT",
            "command_id": str(command.command_id),
        }

    if command.status != "PENDING":
        return {
            "status": "IGNORED",
            "command_id": str(command.command_id),
            "command_status": command.status,
        }

    state = JunctionState.objects.get(
        junction_id=command.controller.junction_id,
    )

    now = timezone.now()

    if fault_type == "TIMEOUT":
        deadline = (
            command.sent_at
            + timedelta(seconds=COMMAND_TIMEOUT_SECONDS)
        )

        if now < deadline:
            raise FaultHandlingError(
                "Command timeout deadline has not elapsed."
            )

    if fault_type == "OFFLINE":
        mode = "FAIL_SAFE"
        controller_status = "OFFLINE"
        severity = AuditLog.Severity.CRITICAL
    else:
        mode = "DEGRADED"
        controller_status = "DEGRADED"
        severity = AuditLog.Severity.ERROR

    if state.mode == "FAIL_SAFE":
        mode = "FAIL_SAFE"

    if command.controller.status == "OFFLINE":
        controller_status = "OFFLINE"
        mode = "FAIL_SAFE"

    previous_desired = state.desired_signals.copy()
    previous_actual = state.actual_signals.copy()

    changes = {
        "mode": mode,
        "desired_signals": ALL_RED.copy(),
        "transition_phase": "IDLE",
        "transition_target": None,
        "transition_started_at": None,
        "transition_deadline": None,
    }

    state = apply_state_changes(
        state,
        changes,
    )

    updated = ControllerCommand.objects.filter(
        pk=command.pk,
        status="PENDING",
    ).update(
        status=fault_type,
        response_message=reason or fault_type,
    )

    if updated != 1:
        raise ConcurrencyConflict(
            "Command status changed concurrently."
        )

    Controller.objects.filter(
        pk=controller_id,
    ).update(
        status=controller_status,
        updated_at=now,
    )

    create_audit_log(
        state=state,
        event_type=f"CONTROLLER_{fault_type}",
        description=reason or f"Controller reported {fault_type}.",
        severity=severity,
        payload={
            "command_id": str(command.command_id),
            "controller_id": controller_id,
            "fault_type": fault_type,
            "previous_desired_signals": previous_desired,
            "last_confirmed_actual_signals": previous_actual,
            "desired_signals": state.desired_signals,
            "mode": state.mode,
            "version": state.version,
            "actual_state_confirmed": False,
        },
    )

    return {
        "status": fault_type,
        "command_id": str(command.command_id),
        "mode": state.mode,
        "controller_status": controller_status,
        "desired_signals": state.desired_signals,
        "actual_signals": state.actual_signals,
        "actual_state_confirmed": False,
        "version": state.version,
    }


def process_controller_nack(
    controller_id,
    command_id,
    reason="Controller rejected command.",
):
    return process_controller_fault(
        controller_id=controller_id,
        command_id=command_id,
        fault_type="NACK",
        reason=reason,
    )


def process_controller_offline(
    controller_id,
    command_id,
    reason="Controller is offline.",
):
    return process_controller_fault(
        controller_id=controller_id,
        command_id=command_id,
        fault_type="OFFLINE",
        reason=reason,
    )


def process_command_timeout(
    controller_id,
    command_id,
):
    return process_controller_fault(
        controller_id=controller_id,
        command_id=command_id,
        fault_type="TIMEOUT",
        reason="Controller acknowledgement deadline exceeded.",
    )


def get_expired_commands():
    """Find pending commands whose ACK deadline has elapsed."""

    cutoff = timezone.now() - timedelta(
        seconds=COMMAND_TIMEOUT_SECONDS
    )

    return ControllerCommand.objects.filter(
        status="PENDING",
        sent_at__lte=cutoff,
    ).order_by("sent_at", "pk")


def scan_command_timeouts():
    """Process expired commands independently."""

    expired = list(
        get_expired_commands().values_list(
            "controller_id",
            "command_id",
        )
    )

    results = []

    for controller_id, command_id in expired:
        try:
            result = process_command_timeout(
                controller_id=controller_id,
                command_id=command_id,
            )

            results.append(result)

        except ConcurrencyConflict:
            results.append({
                "status": "CONCURRENCY_CONFLICT",
                "command_id": str(command_id),
            })

    return results
