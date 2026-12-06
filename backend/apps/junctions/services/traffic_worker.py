from .emergency_service import process_emergency_preemption
from .scheduling_service import process_scheduling_decision
import logging

from django.db import OperationalError, close_old_connections

from apps.junctions.models import Junction

from .transition_coordinator import (
    process_transition_tick,
    ConcurrencyConflict,
    ControllerUnavailable,
    TransitionCoordinatorError,
)

from .signal_state_machine import SignalStateMachineError
from .fault_handler import scan_command_timeouts
from .controller_health import reconcile_offline_controllers


logger = logging.getLogger(__name__)


def run_worker_cycle():
    """Execute one background traffic processing cycle."""

    close_old_connections()

    summary = {
        "junctions_checked": 0,
        "commands_created": 0,
        "timeouts": 0,
        "offline_reconciliations": 0,
        "concurrency_conflicts": 0,
        "errors": 0,
    }

    try:
        timeout_results = scan_command_timeouts()

        for result in timeout_results:
            if result["status"] == "TIMEOUT":
                summary["timeouts"] += 1

            elif result["status"] == "CONCURRENCY_CONFLICT":
                summary["concurrency_conflicts"] += 1

        offline_results = reconcile_offline_controllers()

        for result in offline_results:
            if result["status"] == "OFFLINE":
                summary["offline_reconciliations"] += 1

            elif result["status"] == "CONCURRENCY_CONFLICT":
                summary["concurrency_conflicts"] += 1

    except (OperationalError, ConcurrencyConflict):
        summary["errors"] += 1

        logger.exception(
            "Fault processing failed. Transition cycle skipped."
        )

        return summary

    if summary["concurrency_conflicts"]:
        return summary

    try:
        junction_ids = list(
            Junction.objects.filter(
                is_active=True,
            ).order_by("pk").values_list(
                "pk",
                flat=True,
            )
        )

        for junction_id in junction_ids:

            summary["junctions_checked"] += 1

            try:
                command = process_transition_tick(
                    junction_id=junction_id,
                )

                if command is None:
                    command = process_emergency_preemption(
                        junction_id=junction_id,
                    )

                if command is None:
                    command = process_scheduling_decision(
                        junction_id=junction_id,
                    )

                if command is not None:
                    summary["commands_created"] += 1

                    logger.info(
                        "Transition command created: %s",
                        command.command_id,
                    )

            except ConcurrencyConflict:
                summary["concurrency_conflicts"] += 1

                logger.warning(
                    "Concurrency conflict for junction %s",
                    junction_id,
                )

            except (
                ControllerUnavailable,
                TransitionCoordinatorError,
                SignalStateMachineError,
            ) as exc:
                logger.warning(
                    "Junction %s transition skipped: %s",
                    junction_id,
                    exc,
                )

            except OperationalError:
                summary["errors"] += 1

                logger.exception(
                    "Database error for junction %s",
                    junction_id,
                )

            except Exception:
                summary["errors"] += 1

                logger.exception(
                    "Unexpected worker error for junction %s",
                    junction_id,
                )

    finally:
        close_old_connections()

    return summary


