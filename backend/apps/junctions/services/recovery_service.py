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

from .safety_validator import (
    validate_signal_configuration,
)

from .transition_coordinator import (
    apply_state_changes,
    create_audit_log,
    ConcurrencyConflict,
)


RECOVERY_CLEARANCE_SECONDS = 2
RECOVERY_FEEDBACK_MAX_AGE_SECONDS = 10

RECOVERABLE_MODES = {
    "DEGRADED",
    "FAIL_SAFE",
}


class RecoveryError(Exception):
    """Raised when safe recovery requirements are not met."""


def ensure_no_pending_commands(controller_id):
    if ControllerCommand.objects.filter(
        controller_id=controller_id,
        status="PENDING",
    ).exists():
        raise RecoveryError(
            "Pending controller commands must be resolved."
        )


@transaction.atomic
def register_controller_reconnection(controller_id):
    """Restore connectivity without clearing the fault mode."""

    controller = Controller.objects.get(
        pk=controller_id,
    )

    state = JunctionState.objects.get(
        junction_id=controller.junction_id,
    )

    if state.mode not in RECOVERABLE_MODES:
        raise RecoveryError(
            "Junction is not in a recoverable fault mode."
        )

    ensure_no_pending_commands(controller_id)

    now = timezone.now()

    state = apply_state_changes(
        state,
        {
            "transition_phase": "IDLE",
            "transition_target": None,
            "transition_started_at": None,
            "transition_deadline": None,
            "desired_signals": ALL_RED.copy(),
        },
    )

    Controller.objects.filter(
        pk=controller_id,
    ).update(
        status="ONLINE",
        updated_at=now,
    )

    create_audit_log(
        state=state,
        event_type="CONTROLLER_RECONNECTED",
        description=(
            "Controller reconnected. "
            "Verified recovery is still required."
        ),
        payload={
            "controller_id": controller_id,
            "mode": state.mode,
            "version": state.version,
        },
    )

    return {
        "status": "RECONNECTED",
        "controller_id": controller_id,
        "mode": state.mode,
        "recovery_required": True,
        "version": state.version,
    }


@transaction.atomic
def confirm_recovery_all_red(
    controller_id,
    confirmed_signals,
    expected_version,
):
    """Accept fresh, trusted ALL_RED recovery feedback."""

    controller = Controller.objects.get(
        pk=controller_id,
    )

    state = JunctionState.objects.select_related(
        "junction"
    ).get(
        junction_id=controller.junction_id,
    )

    if not state.junction.is_active:
        raise RecoveryError(
            "Junction is inactive."
        )

    if state.mode not in RECOVERABLE_MODES:
        raise RecoveryError(
            "Junction is not in a recoverable fault mode."
        )

    if controller.status != "ONLINE":
        raise RecoveryError(
            "Controller must be ONLINE."
        )

    if state.version != expected_version:
        raise ConcurrencyConflict(
            "Stale recovery feedback."
        )

    ensure_no_pending_commands(controller_id)

    validate_signal_configuration(
        confirmed_signals
    )

    if confirmed_signals != ALL_RED:
        raise RecoveryError(
            "Recovery requires verified ALL_RED feedback."
        )

    if state.desired_signals != ALL_RED:
        raise RecoveryError(
            "Recovery desired state must be ALL_RED."
        )

    now = timezone.now()

    deadline = now + timedelta(
        seconds=RECOVERY_CLEARANCE_SECONDS
    )

    state = apply_state_changes(
        state,
        {
            "actual_signals": ALL_RED.copy(),
            "desired_signals": ALL_RED.copy(),
            "transition_phase": "ALL_RED",
            "transition_target": None,
            "transition_started_at": now,
            "transition_deadline": deadline,
        },
    )

    Controller.objects.filter(
        pk=controller_id,
    ).update(
        last_ack_at=now,
        updated_at=now,
    )

    create_audit_log(
        state=state,
        event_type="RECOVERY_ALL_RED_CONFIRMED",
        description="Controller confirmed ALL_RED for recovery.",
        payload={
            "controller_id": controller_id,
            "actual_signals": state.actual_signals,
            "clearance_seconds": RECOVERY_CLEARANCE_SECONDS,
            "deadline": deadline.isoformat(),
            "version": state.version,
        },
    )

    return {
        "status": "RECOVERY_CLEARANCE",
        "mode": state.mode,
        "actual_signals": state.actual_signals,
        "deadline": deadline.isoformat(),
        "version": state.version,
    }


@transaction.atomic
def complete_recovery(
    junction_id,
    expected_version,
):
    """Return to automatic mode after verified clearance."""

    state = JunctionState.objects.select_related(
        "junction"
    ).get(
        junction_id=junction_id,
    )

    if not state.junction.is_active:
        raise RecoveryError(
            "Junction is inactive."
        )

    if state.mode not in RECOVERABLE_MODES:
        raise RecoveryError(
            "Junction is not in a recoverable fault mode."
        )

    if state.version != expected_version:
        raise ConcurrencyConflict(
            "Recovery state changed. Reload and retry."
        )

    controller = Controller.objects.filter(
        junction_id=junction_id,
    ).first()

    if controller is None:
        raise RecoveryError(
            "No controller assigned."
        )

    if controller.status != "ONLINE":
        raise RecoveryError(
            "Controller must be ONLINE."
        )

    ensure_no_pending_commands(controller.pk)

    if state.desired_signals != ALL_RED:
        raise RecoveryError(
            "Desired signals must be ALL_RED."
        )

    if state.actual_signals != ALL_RED:
        raise RecoveryError(
            "Actual signals must be verified ALL_RED."
        )

    if state.transition_phase != "ALL_RED":
        raise RecoveryError(
            "Recovery clearance has not started."
        )

    if (
        state.transition_started_at is None
        or state.transition_deadline is None
        or state.transition_target is not None
    ):
        raise RecoveryError(
            "Invalid recovery clearance metadata."
        )

    now = timezone.now()

    minimum_deadline = (
        state.transition_started_at
        + timedelta(seconds=RECOVERY_CLEARANCE_SECONDS)
    )

    if (
        now < state.transition_deadline
        or now < minimum_deadline
    ):
        raise RecoveryError(
            "Recovery clearance has not elapsed."
        )

    feedback_age = now - state.transition_started_at

    if feedback_age > timedelta(
        seconds=RECOVERY_FEEDBACK_MAX_AGE_SECONDS
    ):
        raise RecoveryError(
            "Recovery feedback expired. Confirm ALL_RED again."
        )

    previous_mode = state.mode

    state = apply_state_changes(
        state,
        {
            "mode": "AUTOMATIC",
            "transition_phase": "IDLE",
            "transition_target": None,
            "transition_started_at": None,
            "transition_deadline": None,
        },
    )

    create_audit_log(
        state=state,
        event_type="RECOVERY_COMPLETED",
        description="Junction safely returned to automatic mode.",
        payload={
            "controller_id": controller.pk,
            "previous_mode": previous_mode,
            "mode": state.mode,
            "actual_signals": state.actual_signals,
            "desired_signals": state.desired_signals,
            "version": state.version,
        },
    )

    return {
        "status": "RECOVERED",
        "junction_id": junction_id,
        "mode": state.mode,
        "actual_signals": state.actual_signals,
        "desired_signals": state.desired_signals,
        "version": state.version,
    }
