from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.controllers.models import (
    Controller,
    ControllerCommand,
)

from apps.controllers.services.simulator import (
    SimulatorError,
    validate_simulation_options,
    process_simulated_command,
    run_simulator_cycle,
)

from apps.junctions.models import (
    Junction,
    JunctionState,
)

from apps.junctions.services.signal_state_machine import (
    NORTH_SOUTH,
    EAST_WEST,
    ALL_RED,
)

from apps.junctions.services.transition_coordinator import (
    request_transition,
)

from apps.junctions.services.fault_handler import (
    scan_command_timeouts,
    COMMAND_TIMEOUT_SECONDS,
)

from apps.audit.models import AuditLog


class ControllerSimulatorTests(TestCase):

    def setUp(self):

        self.junction = Junction.objects.create(
            code="SIM-J01",
            name="Simulator Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            mode="AUTOMATIC",
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="Simulator Controller",
            status="ONLINE",
        )

    def start_transition(self):

        return request_transition(
            junction_id=self.junction.pk,
            target=EAST_WEST.copy(),
        )

    def refresh(self, command=None):

        self.state.refresh_from_db()
        self.controller.refresh_from_db()

        if command is not None:
            command.refresh_from_db()

    def age_command(self, command, seconds):

        ControllerCommand.objects.filter(
            pk=command.pk,
        ).update(
            sent_at=timezone.now() - timedelta(
                seconds=seconds,
            ),
        )

        command.refresh_from_db()

    def test_ack_mode(self):

        command = self.start_transition()

        result = run_simulator_cycle(
            mode="ACK",
        )

        self.refresh(command)

        self.assertEqual(
            result["acknowledged"],
            1,
        )

        self.assertEqual(command.status, "ACK")

        self.assertEqual(
            self.state.actual_signals,
            command.desired_state,
        )

    def test_ack_starts_yellow_timer(self):

        command = self.start_transition()

        run_simulator_cycle(mode="ACK")

        self.refresh(command)

        self.assertEqual(
            self.state.transition_phase,
            "YELLOW",
        )

        self.assertIsNotNone(
            self.state.transition_started_at,
        )

        self.assertIsNotNone(
            self.state.transition_deadline,
        )

        duration = (
            self.state.transition_deadline
            - self.state.transition_started_at
        ).total_seconds()

        self.assertEqual(duration, 5)

    def test_ack_creates_audit_record(self):

        self.start_transition()

        run_simulator_cycle(mode="ACK")

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="CONTROLLER_ACK",
            ).exists()
        )

    def test_nack_mode(self):

        command = self.start_transition()

        result = run_simulator_cycle(
            mode="NACK",
        )

        self.refresh(command)

        self.assertEqual(result["rejected"], 1)
        self.assertEqual(command.status, "NACK")
        self.assertEqual(self.state.mode, "DEGRADED")

        self.assertEqual(
            self.controller.status,
            "DEGRADED",
        )

    def test_nack_preserves_last_actual_state(self):

        command = self.start_transition()

        run_simulator_cycle(mode="NACK")

        self.refresh(command)

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

        self.assertEqual(
            self.state.desired_signals,
            ALL_RED,
        )

    def test_delayed_ack_waits(self):

        command = self.start_transition()

        result = process_simulated_command(
            command=command,
            mode="DELAYED_ACK",
            delay_seconds=3,
            now=command.sent_at,
        )

        self.refresh(command)

        self.assertEqual(
            result["status"],
            "WAITING",
        )

        self.assertEqual(command.status, "PENDING")

        self.assertIsNone(
            self.state.transition_deadline,
        )

    def test_delayed_ack_before_timeout(self):

        command = self.start_transition()

        self.age_command(command, 4)

        result = run_simulator_cycle(
            mode="DELAYED_ACK",
            delay_seconds=3,
        )

        self.refresh(command)

        self.assertEqual(
            result["acknowledged"],
            1,
        )

        self.assertEqual(command.status, "ACK")

    def test_delayed_ack_after_timeout(self):

        command = self.start_transition()

        self.age_command(
            command,
            COMMAND_TIMEOUT_SECONDS + 2,
        )

        result = run_simulator_cycle(
            mode="DELAYED_ACK",
            delay_seconds=11,
        )

        self.refresh(command)

        self.assertEqual(result["timeouts"], 1)
        self.assertEqual(command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")

    def test_offline_mode(self):

        command = self.start_transition()

        result = run_simulator_cycle(
            mode="OFFLINE",
            controller_id=self.controller.pk,
        )

        self.refresh(command)

        self.assertEqual(result["offline"], 1)

        self.assertEqual(
            self.controller.status,
            "OFFLINE",
        )

        self.assertEqual(
            self.state.mode,
            "FAIL_SAFE",
        )

        self.assertEqual(command.status, "OFFLINE")

    def test_offline_without_pending_command(self):

        run_simulator_cycle(
            mode="OFFLINE",
            controller_id=self.controller.pk,
        )

        self.refresh()

        self.assertEqual(
            self.controller.status,
            "OFFLINE",
        )

        self.assertEqual(
            self.state.mode,
            "FAIL_SAFE",
        )

    def test_silent_mode(self):

        command = self.start_transition()

        result = run_simulator_cycle(
            mode="SILENT",
        )

        self.refresh(command)

        self.assertEqual(result["silent"], 1)
        self.assertEqual(command.status, "PENDING")

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_silent_command_eventually_times_out(self):

        command = self.start_transition()

        run_simulator_cycle(mode="SILENT")

        self.age_command(
            command,
            COMMAND_TIMEOUT_SECONDS + 1,
        )

        scan_command_timeouts()

        self.refresh(command)

        self.assertEqual(command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")

    def test_duplicate_processing_skipped(self):

        command = self.start_transition()

        run_simulator_cycle(mode="ACK")

        self.refresh(command)

        version = self.state.version

        result = process_simulated_command(
            command=command,
            mode="ACK",
        )

        self.refresh(command)

        self.assertEqual(result["status"], "SKIPPED")

        self.assertEqual(
            self.state.version,
            version,
        )

    def test_no_pending_commands(self):

        result = run_simulator_cycle(
            mode="ACK",
        )

        self.assertEqual(
            result["commands_checked"],
            0,
        )

        self.assertEqual(
            result["acknowledged"],
            0,
        )

    def create_second_controller(self):

        junction = Junction.objects.create(
            code="SIM-J02",
            name="Second Simulator Junction",
            is_active=True,
        )

        JunctionState.objects.create(
            junction=junction,
            mode="AUTOMATIC",
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        controller = Controller.objects.create(
            junction=junction,
            name="Second Controller",
            status="ONLINE",
        )

        command = request_transition(
            junction_id=junction.pk,
            target=EAST_WEST.copy(),
        )

        return controller, command

    def test_multiple_controllers_processed(self):

        command1 = self.start_transition()

        controller2, command2 = (
            self.create_second_controller()
        )

        result = run_simulator_cycle(
            mode="ACK",
        )

        command1.refresh_from_db()
        command2.refresh_from_db()

        self.assertEqual(
            result["acknowledged"],
            2,
        )

        self.assertEqual(command1.status, "ACK")
        self.assertEqual(command2.status, "ACK")

    def test_controller_id_filter(self):

        command1 = self.start_transition()

        controller2, command2 = (
            self.create_second_controller()
        )

        result = run_simulator_cycle(
            mode="ACK",
            controller_id=self.controller.pk,
        )

        command1.refresh_from_db()
        command2.refresh_from_db()

        self.assertEqual(
            result["acknowledged"],
            1,
        )

        self.assertEqual(command1.status, "ACK")
        self.assertEqual(command2.status, "PENDING")

    def test_offline_isolated_to_selected_controller(self):

        self.start_transition()

        controller2, command2 = (
            self.create_second_controller()
        )

        run_simulator_cycle(
            mode="OFFLINE",
            controller_id=self.controller.pk,
        )

        self.refresh()

        controller2.refresh_from_db()
        command2.refresh_from_db()

        self.assertEqual(
            self.controller.status,
            "OFFLINE",
        )

        self.assertEqual(
            controller2.status,
            "ONLINE",
        )

        self.assertEqual(
            command2.status,
            "PENDING",
        )

    def test_invalid_mode_rejected(self):

        with self.assertRaises(SimulatorError):

            validate_simulation_options(
                "INVALID",
                0,
            )

    def test_negative_delay_rejected(self):

        with self.assertRaises(SimulatorError):

            validate_simulation_options(
                "DELAYED_ACK",
                -1,
            )

    def test_infinite_delay_rejected(self):

        with self.assertRaises(SimulatorError):

            validate_simulation_options(
                "DELAYED_ACK",
                float("inf"),
            )

    def test_nan_delay_rejected(self):

        with self.assertRaises(SimulatorError):

            validate_simulation_options(
                "DELAYED_ACK",
                float("nan"),
            )

    def test_inactive_junction_skipped(self):

        command = self.start_transition()

        Junction.objects.filter(
            pk=self.junction.pk,
        ).update(
            is_active=False,
        )

        result = run_simulator_cycle(
            mode="ACK",
        )

        command.refresh_from_db()

        self.assertEqual(
            result["commands_checked"],
            0,
        )

        self.assertEqual(command.status, "PENDING")
