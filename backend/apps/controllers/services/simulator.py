import math

from datetime import timedelta

from django.utils import timezone

from apps.controllers.models import (
    Controller,
    ControllerCommand,
)

from apps.junctions.services.transition_coordinator import (
    process_controller_ack,
)

from apps.junctions.services.fault_handler import (
    process_controller_nack,
)

from apps.junctions.services.controller_health import (
    mark_controller_offline,
)


SIMULATION_MODES = {
    "ACK",
    "NACK",
    "DELAYED_ACK",
    "OFFLINE",
    "SILENT",
}


class SimulatorError(Exception):
    pass


def validate_simulation_options(mode, delay_seconds):

    if mode not in SIMULATION_MODES:
        raise SimulatorError(
            "Unsupported simulation mode."
        )

    if (
        not math.isfinite(delay_seconds)
        or delay_seconds < 0
    ):
        raise SimulatorError(
            "Delay must be finite and non-negative."
        )


def process_simulated_command(
    command,
    mode="ACK",
    delay_seconds=0,
    now=None,
):

    validate_simulation_options(
        mode,
        delay_seconds,
    )

    if now is None:
        now = timezone.now()

    command.refresh_from_db()

    if command.status != "PENDING":
        return {
            "status": "SKIPPED",
            "command_id": str(command.command_id),
            "reason": "Command is no longer pending.",
        }

    controller = Controller.objects.get(
        pk=command.controller_id,
    )

    if mode == "OFFLINE":
        return mark_controller_offline(
            controller_id=controller.pk,
            reason="Simulated controller disconnection.",
        )

    if controller.status != "ONLINE":
        return {
            "status": "SKIPPED",
            "command_id": str(command.command_id),
            "reason": "Controller is not ONLINE.",
        }

    if mode == "SILENT":
        return {
            "status": "SILENT",
            "command_id": str(command.command_id),
        }

    if mode == "DELAYED_ACK":

        ready_at = command.sent_at + timedelta(
            seconds=delay_seconds,
        )

        if now < ready_at:
            return {
                "status": "WAITING",
                "command_id": str(command.command_id),
                "ready_at": ready_at.isoformat(),
            }

    if mode == "NACK":
        return process_controller_nack(
            controller_id=controller.pk,
            command_id=command.command_id,
            reason="Simulated controller rejection.",
        )

    if mode in {"ACK", "DELAYED_ACK"}:
        return process_controller_ack(
            controller_id=controller.pk,
            command_id=command.command_id,
            confirmed_signals=command.desired_state.copy(),
        )

    raise SimulatorError(
        "Simulation mode could not be processed."
    )


def run_simulator_cycle(
    mode="ACK",
    delay_seconds=0,
    controller_id=None,
):

    validate_simulation_options(
        mode,
        delay_seconds,
    )

    summary = {
        "commands_checked": 0,
        "acknowledged": 0,
        "rejected": 0,
        "offline": 0,
        "waiting": 0,
        "silent": 0,
        "skipped": 0,
        "timeouts": 0,
    }

    if mode == "OFFLINE":

        controllers = Controller.objects.filter(
            junction__is_active=True,
        ).exclude(
            status="OFFLINE",
        )

        if controller_id is not None:
            controllers = controllers.filter(
                pk=controller_id,
            )

        for controller in controllers.order_by("pk"):

            result = mark_controller_offline(
                controller_id=controller.pk,
                reason="Simulated controller disconnection.",
            )

            if result["status"] == "OFFLINE":
                summary["offline"] += 1
            else:
                summary["skipped"] += 1

        return summary

    commands = ControllerCommand.objects.filter(
        status="PENDING",
        controller__junction__is_active=True,
    ).order_by(
        "sent_at",
        "pk",
    )

    if controller_id is not None:
        commands = commands.filter(
            controller_id=controller_id,
        )

    now = timezone.now()

    for command in list(commands):

        summary["commands_checked"] += 1

        result = process_simulated_command(
            command=command,
            mode=mode,
            delay_seconds=delay_seconds,
            now=now,
        )

        result_status = result["status"]

        if result_status == "ACK":
            summary["acknowledged"] += 1

        elif result_status == "NACK":
            summary["rejected"] += 1

        elif result_status == "OFFLINE":
            summary["offline"] += 1

        elif result_status == "WAITING":
            summary["waiting"] += 1

        elif result_status == "SILENT":
            summary["silent"] += 1

        elif result_status == "TIMEOUT":
            summary["timeouts"] += 1

        else:
            summary["skipped"] += 1

    return summary
