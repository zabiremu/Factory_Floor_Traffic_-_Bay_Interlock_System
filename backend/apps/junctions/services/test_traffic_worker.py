from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from apps.junctions.models import Junction, JunctionState
from apps.controllers.models import Controller, ControllerCommand

from .signal_state_machine import (
    NORTH_SOUTH,
    EAST_WEST,
    ALL_RED,
)

from .transition_coordinator import (
    request_transition,
    process_controller_ack,
    ConcurrencyConflict,
)

from .fault_handler import COMMAND_TIMEOUT_SECONDS

from .traffic_worker import run_worker_cycle


class TrafficWorkerTests(TestCase):

    def setUp(self):

        self.junction = Junction.objects.create(
            code="WORKER-J01",
            name="Worker Test Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="Worker Test Controller",
            status="ONLINE",
        )

    def refresh(self):
        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def start(self):
        return request_transition(
            self.junction.pk,
            EAST_WEST,
        )

    def ack(self, command):
        result = process_controller_ack(
            controller_id=self.controller.pk,
            command_id=command.command_id,
            confirmed_signals=command.desired_state,
        )

        self.assertEqual(result["status"], "ACK")

        self.refresh()

        return result

    def run_at(self, moment):

        with patch(
            "django.utils.timezone.now",
            return_value=moment,
        ):
            result = run_worker_cycle()

        self.refresh()

        return result

    def test_idle_junction_creates_no_command(self):

        result = run_worker_cycle()

        self.assertEqual(result["junctions_checked"], 1)
        self.assertEqual(result["commands_created"], 0)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_pending_ack_prevents_advancement(self):

        self.start()

        result = run_worker_cycle()

        self.refresh()

        self.assertEqual(result["commands_created"], 0)
        self.assertEqual(self.state.transition_phase, "YELLOW")
        self.assertIsNone(self.state.transition_deadline)

    def test_yellow_timer_not_elapsed(self):

        command = self.start()
        self.ack(command)

        future = (
            self.state.transition_started_at
            + timedelta(seconds=4)
        )

        result = self.run_at(future)

        self.assertEqual(result["commands_created"], 0)
        self.assertEqual(self.state.transition_phase, "YELLOW")

    def test_yellow_timer_advances_to_all_red(self):

        command = self.start()
        self.ack(command)

        future = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        result = self.run_at(future)

        self.assertEqual(result["commands_created"], 1)
        self.assertEqual(self.state.transition_phase, "ALL_RED")
        self.assertEqual(self.state.desired_signals, ALL_RED)

        pending = ControllerCommand.objects.get(
            controller=self.controller,
            status="PENDING",
        )

        self.assertEqual(pending.desired_state, ALL_RED)

    def test_full_transition_with_worker(self):

        yellow_command = self.start()
        self.ack(yellow_command)

        yellow_end = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        self.run_at(yellow_end)

        red_command = ControllerCommand.objects.get(
            controller=self.controller,
            status="PENDING",
        )

        with patch(
            "django.utils.timezone.now",
            return_value=yellow_end + timedelta(milliseconds=10),
        ):
            self.ack(red_command)

        red_end = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        result = self.run_at(red_end)

        self.assertEqual(result["commands_created"], 1)

        self.assertEqual(
            self.state.transition_phase,
            "GREEN_PENDING",
        )

        self.assertEqual(
            self.state.desired_signals,
            EAST_WEST,
        )

        self.assertEqual(
            self.state.actual_signals,
            ALL_RED,
        )

        green_command = ControllerCommand.objects.get(
            controller=self.controller,
            status="PENDING",
        )

        with patch(
            "django.utils.timezone.now",
            return_value=red_end + timedelta(milliseconds=10),
        ):
            self.ack(green_command)

        self.assertEqual(self.state.transition_phase, "IDLE")
        self.assertEqual(self.state.actual_signals, EAST_WEST)
        self.assertEqual(self.state.desired_signals, EAST_WEST)

    def test_worker_detects_command_timeout(self):

        command = self.start()

        ControllerCommand.objects.filter(
            pk=command.pk,
        ).update(
            sent_at=timezone.now() - timedelta(
                seconds=COMMAND_TIMEOUT_SECONDS + 1
            )
        )

        result = run_worker_cycle()

        command.refresh_from_db()
        self.refresh()

        self.assertEqual(result["timeouts"], 1)
        self.assertEqual(command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(self.state.desired_signals, ALL_RED)
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)

    def test_worker_reconciles_offline_controller(self):

        Controller.objects.filter(
            pk=self.controller.pk,
        ).update(
            status="OFFLINE",
        )

        result = run_worker_cycle()

        self.refresh()

        self.assertEqual(result["offline_reconciliations"], 1)
        self.assertEqual(self.state.mode, "FAIL_SAFE")
        self.assertEqual(self.state.desired_signals, ALL_RED)

    def test_inactive_junction_is_skipped(self):

        Junction.objects.filter(
            pk=self.junction.pk,
        ).update(
            is_active=False,
        )

        result = run_worker_cycle()

        self.assertEqual(result["junctions_checked"], 0)
        self.assertEqual(result["commands_created"], 0)

    def test_new_junction_discovered_dynamically(self):

        first_result = run_worker_cycle()

        self.assertEqual(
            first_result["junctions_checked"],
            1,
        )

        second_junction = Junction.objects.create(
            code="WORKER-J02",
            name="Second Worker Junction",
            is_active=True,
        )

        JunctionState.objects.create(
            junction=second_junction,
            desired_signals=ALL_RED.copy(),
            actual_signals=ALL_RED.copy(),
        )

        Controller.objects.create(
            junction=second_junction,
            name="Second Worker Controller",
            status="ONLINE",
        )

        second_result = run_worker_cycle()

        self.assertEqual(
            second_result["junctions_checked"],
            2,
        )

    def test_concurrency_conflict_handled(self):

        with patch(
            "apps.junctions.services.traffic_worker.process_transition_tick",
            side_effect=ConcurrencyConflict("Test conflict"),
        ):
            result = run_worker_cycle()

        self.assertEqual(
            result["concurrency_conflicts"],
            1,
        )

        self.assertEqual(result["commands_created"], 0)

    def test_management_command_single_cycle(self):

        output = StringIO()

        call_command(
            "run_traffic_worker",
            once=True,
            stdout=output,
        )

        self.assertIn(
            "TRAFFIC WORKER STARTED",
            output.getvalue(),
        )

        self.assertIn(
            "Cycle 1",
            output.getvalue(),
        )

    def test_invalid_polling_interval_rejected(self):

        with self.assertRaises(CommandError):
            call_command(
                "run_traffic_worker",
                interval=0,
                once=True,
                stdout=StringIO(),
            )
