from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import AuditLog

from apps.controllers.models import (
    Controller,
    ControllerCommand,
)

from apps.controllers.services.simulator import (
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

from apps.junctions.services.safety_validator import (
    validate_signal_configuration,
)

from apps.junctions.services.transition_coordinator import (
    request_transition,
    process_transition_tick,
    process_controller_ack,
)

from apps.junctions.services.scheduling_engine import (
    WaitingVehicle,
)

from apps.junctions.services.scheduling_service import (
    process_scheduling_decision,
)

from apps.junctions.services.emergency_service import (
    process_emergency_preemption,
)

from apps.junctions.services.manual_override_service import (
    request_manual_override,
    return_to_automatic,
)

from apps.junctions.services.fault_handler import (
    scan_command_timeouts,
    COMMAND_TIMEOUT_SECONDS,
)

from apps.junctions.services.recovery_service import (
    register_controller_reconnection,
    confirm_recovery_all_red,
    complete_recovery,
)

from apps.junctions.services.traffic_worker import (
    run_worker_cycle,
)


class TrafficSystemEndToEndTests(TestCase):

    def setUp(self):

        self.junction = Junction.objects.create(
            code="E2E-J01",
            name="End To End Junction",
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
            name="E2E Controller",
            status="ONLINE",
        )

        self.operator = get_user_model().objects.create_user(
            username="e2e_operator",
            password="test-password",
            is_staff=True,
        )

        self.clock = timezone.now()

    def refresh(self):

        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def assert_safe(self):

        self.refresh()

        validate_signal_configuration(
            self.state.desired_signals,
        )

        validate_signal_configuration(
            self.state.actual_signals,
        )

    def start_transition(self):

        return request_transition(
            junction_id=self.junction.pk,
            target=EAST_WEST.copy(),
        )

    def acknowledge(self):

        self.clock = max(
            self.clock,
            timezone.now(),
        )

        with patch(
            "apps.junctions.services.transition_coordinator.timezone.now",
            return_value=self.clock,
        ):

            result = run_simulator_cycle(
                mode="ACK",
                controller_id=self.controller.pk,
            )

        self.assertEqual(
            result["acknowledged"],
            1,
        )

        self.assert_safe()

    def advance(self):

        self.refresh()

        self.assertIsNotNone(
            self.state.transition_deadline,
        )

        self.clock = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        with patch(
            "apps.junctions.services.transition_coordinator.timezone.now",
            return_value=self.clock,
        ):

            command = process_transition_tick(
                junction_id=self.junction.pk,
            )

        self.assertIsNotNone(command)

        self.assert_safe()

        return command

    def finish_transition(self):

        self.acknowledge()

        self.advance()

        self.acknowledge()

        self.advance()

        self.acknowledge()

        self.refresh()

    def waiting_vehicle(
        self,
        vehicle_type="TRUCK",
        direction="EAST",
        waiting_seconds=30,
    ):

        return WaitingVehicle(
            vehicle_id="E2E-VEHICLE",
            vehicle_type=vehicle_type,
            direction=direction,
            waiting_seconds=waiting_seconds,
        )

    # Normal transition workflow

    def test_complete_safe_transition(self):

        self.start_transition()

        self.finish_transition()

        self.assertEqual(
            self.state.transition_phase,
            "IDLE",
        )

        self.assertEqual(
            self.state.actual_signals,
            EAST_WEST,
        )

        self.assertEqual(
            self.state.desired_signals,
            EAST_WEST,
        )

    def test_actual_state_not_changed_before_ack(self):

        self.start_transition()

        self.refresh()

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

        self.assertNotEqual(
            self.state.desired_signals,
            self.state.actual_signals,
        )

        self.assertIsNone(
            self.state.transition_deadline,
        )

    def test_no_ack_no_transition_progress(self):

        self.start_transition()

        command = process_transition_tick(
            junction_id=self.junction.pk,
        )

        self.assertIsNone(command)

        self.refresh()

        self.assertEqual(
            self.state.transition_phase,
            "YELLOW",
        )

    def test_yellow_clearance_duration(self):

        self.start_transition()

        self.acknowledge()

        duration = (
            self.state.transition_deadline
            - self.state.transition_started_at
        ).total_seconds()

        self.assertEqual(duration, 5)

    def test_all_red_clearance_duration(self):

        self.start_transition()

        self.acknowledge()

        self.advance()

        self.acknowledge()

        self.assertEqual(
            self.state.actual_signals,
            ALL_RED,
        )

        duration = (
            self.state.transition_deadline
            - self.state.transition_started_at
        ).total_seconds()

        self.assertEqual(duration, 2)

    def test_early_tick_cannot_skip_clearance(self):

        self.start_transition()

        self.acknowledge()

        early_time = (
            self.state.transition_deadline
            - timedelta(seconds=1)
        )

        with patch(
            "apps.junctions.services.transition_coordinator.timezone.now",
            return_value=early_time,
        ):

            command = process_transition_tick(
                junction_id=self.junction.pk,
            )

        self.assertIsNone(command)

        self.refresh()

        self.assertEqual(
            self.state.transition_phase,
            "YELLOW",
        )

    def test_three_commands_acknowledged(self):

        self.start_transition()

        self.finish_transition()

        commands = ControllerCommand.objects.filter(
            controller=self.controller,
        )

        self.assertEqual(commands.count(), 3)

        self.assertEqual(
            commands.filter(status="ACK").count(),
            3,
        )

    # Automatic scheduling

    def test_scheduler_starts_safe_transition(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            updated_at=timezone.now()
            - timedelta(seconds=30),
        )

        vehicles = [
            self.waiting_vehicle(),
        ]

        with patch(
            "apps.junctions.services.scheduling_service.get_waiting_vehicles",
            return_value=vehicles,
        ):

            command = process_scheduling_decision(
                junction_id=self.junction.pk,
            )

        self.assertIsNotNone(command)

        self.finish_transition()

        self.assertEqual(
            self.state.actual_signals,
            EAST_WEST,
        )

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="SCHEDULING_DECISION",
            ).exists()
        )

    def test_worker_starts_scheduled_transition(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            updated_at=timezone.now()
            - timedelta(seconds=30),
        )

        vehicles = [
            self.waiting_vehicle(),
        ]

        with patch(
            "apps.junctions.services.scheduling_service.get_waiting_vehicles",
            return_value=vehicles,
        ), patch(
            "apps.junctions.services.emergency_service.get_waiting_vehicles",
            return_value=vehicles,
        ):

            result = run_worker_cycle()

        self.assertEqual(
            result["commands_created"],
            1,
        )

        self.refresh()

        self.assertEqual(
            self.state.transition_phase,
            "YELLOW",
        )

    # Emergency preemption

    def test_emergency_bypasses_minimum_green(self):

        vehicles = [
            self.waiting_vehicle(
                vehicle_type="EMERGENCY",
                waiting_seconds=1,
            )
        ]

        with patch(
            "apps.junctions.services.emergency_service.get_waiting_vehicles",
            return_value=vehicles,
        ):

            command = process_emergency_preemption(
                junction_id=self.junction.pk,
            )

        self.assertIsNotNone(command)

        self.refresh()

        self.assertEqual(
            self.state.mode,
            "EMERGENCY",
        )

        self.finish_transition()

        self.assertEqual(
            self.state.actual_signals,
            EAST_WEST,
        )

    def test_emergency_overrides_manual_mode(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            mode="MANUAL",
        )

        vehicles = [
            self.waiting_vehicle(
                vehicle_type="EMERGENCY",
            )
        ]

        with patch(
            "apps.junctions.services.emergency_service.get_waiting_vehicles",
            return_value=vehicles,
        ):

            command = process_emergency_preemption(
                junction_id=self.junction.pk,
            )

        self.assertIsNotNone(command)

        self.refresh()

        self.assertEqual(
            self.state.mode,
            "EMERGENCY",
        )

    def test_emergency_clear_returns_automatic(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            mode="EMERGENCY",
        )

        with patch(
            "apps.junctions.services.emergency_service.get_waiting_vehicles",
            return_value=[],
        ):

            process_emergency_preemption(
                junction_id=self.junction.pk,
            )

        self.refresh()

        self.assertEqual(
            self.state.mode,
            "AUTOMATIC",
        )

    # Manual override

    def test_manual_override_complete_workflow(self):

        with patch(
            "apps.junctions.services.manual_override_service.get_waiting_vehicles",
            return_value=[],
        ):

            result = request_manual_override(
                junction_id=self.junction.pk,
                target_phase="EW",
                expected_version=self.state.version,
                actor=self.operator,
                reason="E2E manual override",
            )

        self.assertEqual(
            result["status"],
            "TRANSITION_REQUESTED",
        )

        self.finish_transition()

        self.assertEqual(
            self.state.mode,
            "MANUAL",
        )

        self.assertEqual(
            self.state.actual_signals,
            EAST_WEST,
        )

    def test_manual_return_to_automatic(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            mode="MANUAL",
        )

        self.refresh()

        with patch(
            "apps.junctions.services.manual_override_service.get_waiting_vehicles",
            return_value=[],
        ):

            result = return_to_automatic(
                junction_id=self.junction.pk,
                expected_version=self.state.version,
                actor=self.operator,
                reason="Restore automatic control",
            )

        self.refresh()

        self.assertEqual(
            result["status"],
            "AUTOMATIC_MODE_RESTORED",
        )

        self.assertEqual(
            self.state.mode,
            "AUTOMATIC",
        )

    # Controller fault handling

    def test_nack_blocks_transition_progress(self):

        command = self.start_transition()

        run_simulator_cycle(
            mode="NACK",
            controller_id=self.controller.pk,
        )

        self.refresh()

        command.refresh_from_db()

        self.assertEqual(command.status, "NACK")
        self.assertEqual(self.state.mode, "DEGRADED")

        self.assertEqual(
            self.state.desired_signals,
            ALL_RED,
        )

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

        self.assertIsNone(
            process_transition_tick(
                junction_id=self.junction.pk,
            )
        )

    def test_offline_enters_fail_safe(self):

        self.start_transition()

        run_simulator_cycle(
            mode="OFFLINE",
            controller_id=self.controller.pk,
        )

        self.refresh()

        self.assertEqual(
            self.state.mode,
            "FAIL_SAFE",
        )

        self.assertEqual(
            self.controller.status,
            "OFFLINE",
        )

        self.assertEqual(
            self.state.desired_signals,
            ALL_RED,
        )

    def test_timeout_enters_degraded(self):

        command = self.start_transition()

        ControllerCommand.objects.filter(
            pk=command.pk,
        ).update(
            sent_at=timezone.now()
            - timedelta(
                seconds=COMMAND_TIMEOUT_SECONDS + 1,
            ),
        )

        scan_command_timeouts()

        command.refresh_from_db()

        self.refresh()

        self.assertEqual(command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")

    def test_late_ack_cannot_restore_faulted_state(self):

        command = self.start_transition()

        run_simulator_cycle(
            mode="NACK",
            controller_id=self.controller.pk,
        )

        result = process_controller_ack(
            controller_id=self.controller.pk,
            command_id=command.command_id,
            confirmed_signals=command.desired_state,
        )

        self.refresh()

        self.assertEqual(
            result["status"],
            "ACK_REJECTED",
        )

        self.assertEqual(
            self.state.mode,
            "DEGRADED",
        )

    # Fail-safe recovery

    def test_complete_fail_safe_recovery(self):

        run_simulator_cycle(
            mode="OFFLINE",
            controller_id=self.controller.pk,
        )

        register_controller_reconnection(
            controller_id=self.controller.pk,
        )

        self.refresh()

        confirm_recovery_all_red(
            controller_id=self.controller.pk,
            confirmed_signals=ALL_RED.copy(),
            expected_version=self.state.version,
        )

        self.refresh()

        recovery_time = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        with patch(
            "apps.junctions.services.recovery_service.timezone.now",
            return_value=recovery_time,
        ):

            complete_recovery(
                junction_id=self.junction.pk,
                expected_version=self.state.version,
            )

        self.refresh()

        self.assertEqual(
            self.state.mode,
            "AUTOMATIC",
        )

        self.assertEqual(
            self.state.actual_signals,
            ALL_RED,
        )

        self.assertEqual(
            self.controller.status,
            "ONLINE",
        )

    # Audit history

    def test_complete_transition_audit_history(self):

        self.start_transition()

        self.finish_transition()

        logs = AuditLog.objects.filter(
            junction=self.junction,
        )

        self.assertEqual(
            logs.filter(
                event_type="TRANSITION_STARTED",
            ).count(),
            1,
        )

        self.assertEqual(
            logs.filter(
                event_type="TRANSITION_ADVANCED",
            ).count(),
            2,
        )

        self.assertEqual(
            logs.filter(
                event_type="CONTROLLER_ACK",
            ).count(),
            3,
        )
