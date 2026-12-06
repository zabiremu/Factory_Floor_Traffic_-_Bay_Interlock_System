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


@transaction.atomic
def mark_controller_offline(
    controller_id,
    reason="Controller connection lost.",
):
    """Enter fail-safe even without a pending command."""

    controller = Controller.objects.get(
        pk=controller_id,
    )

    state = JunctionState.objects.get(
        junction_id=controller.junction_id,
    )

    pending_commands = ControllerCommand.objects.filter(
        controller_id=controller_id,
        status="PENDING",
    )

    if (
        controller.status == "OFFLINE"
        and state.mode == "FAIL_SAFE"
        and state.desired_signals == ALL_RED
        and state.transition_phase == "IDLE"
        and not pending_commands.exists()
    ):
        return {
            "status": "DUPLICATE_OFFLINE",
            "controller_id": controller_id,
            "mode": state.mode,
            "version": state.version,
        }

    now = timezone.now()

    previous_mode = state.mode
    previous_actual = state.actual_signals.copy()
    previous_desired = state.desired_signals.copy()

    command_ids = list(
        pending_commands.values_list(
            "command_id",
            flat=True,
        )
    )

    changes = {
        "mode": "FAIL_SAFE",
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

    updated_commands = pending_commands.filter(
        command_id__in=command_ids,
    ).update(
        status="OFFLINE",
        response_message=reason,
    )

    if updated_commands != len(command_ids):
        raise ConcurrencyConflict(
            "Pending commands changed concurrently."
        )

    Controller.objects.filter(
        pk=controller_id,
    ).update(
        status="OFFLINE",
        updated_at=now,
    )

    create_audit_log(
        state=state,
        event_type="CONTROLLER_CONNECTION_LOST",
        description=reason,
        severity=AuditLog.Severity.CRITICAL,
        payload={
            "controller_id": controller_id,
            "previous_mode": previous_mode,
            "mode": state.mode,
            "previous_desired_signals": previous_desired,
            "last_confirmed_actual_signals": previous_actual,
            "desired_signals": state.desired_signals,
            "affected_commands": [
                str(command_id)
                for command_id in command_ids
            ],
            "actual_state_confirmed": False,
            "version": state.version,
        },
    )

    return {
        "status": "OFFLINE",
        "controller_id": controller_id,
        "junction_id": state.junction_id,
        "mode": state.mode,
        "controller_status": "OFFLINE",
        "affected_commands": updated_commands,
        "desired_signals": state.desired_signals,
        "actual_signals": state.actual_signals,
        "actual_state_confirmed": False,
        "version": state.version,
    }


def reconcile_offline_controllers():
    """Reconcile persisted OFFLINE controllers with junction state."""

    controller_ids = list(
        Controller.objects.filter(
            status="OFFLINE",
        ).order_by("pk").values_list(
            "pk",
            flat=True,
        )
    )

    results = []

    for controller_id in controller_ids:
        try:
            result = mark_controller_offline(
                controller_id=controller_id,
                reason="Offline controller reconciliation.",
            )

            results.append(result)

        except ConcurrencyConflict:
            results.append({
                "status": "CONCURRENCY_CONFLICT",
                "controller_id": controller_id,
            })

    return results
