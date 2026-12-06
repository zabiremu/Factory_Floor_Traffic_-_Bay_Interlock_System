from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.junctions.models import Junction, JunctionState
from apps.controllers.models import Controller, ControllerCommand
from apps.audit.models import AuditLog

from .signal_state_machine import (
    NORTH_SOUTH,
    EAST_WEST,
    ALL_RED,
)

from .scheduling_engine import WaitingVehicle

from .emergency_service import process_emergency_preemption

from .transition_coordinator import (
    request_transition,
    process_controller_ack,
    process_transition_tick,
    ConcurrencyConflict,
)

from .traffic_worker import run_worker_cycle


class EmergencyServiceTests(TestCase):

    def setUp(self):

        self.junction = Junction.objects.create(
            code="EMERGENCY-J01",
            name="Emergency Test Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
            mode="AUTOMATIC",
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="Emergency Test Controller",
            status="ONLINE",
        )

    def refresh(self):
        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def vehicle(
        self,
        vehicle_id="EM-001",
        direction="EAST",
        wait=10,
        vehicle_type="EMERGENCY",
    ):
        return WaitingVehicle(
            vehicle_id=vehicle_id,
            vehicle_type=vehicle_type,
            direction=direction,
            waiting_seconds=wait,
        )

    def set_mode(self, mode):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(mode=mode)

        self.refresh()

    def preempt(self, vehicles):

        with patch(
            "apps.junctions.services.emergency_service.get_waiting_vehicles",
            return_value=vehicles,
        ):
            result = process_emergency_preemption(
                junction_id=self.junction.pk,
            )

        self.refresh()

        return result

    def ack(self, command, moment=None):

        if moment is None:
            moment = timezone.now()

        with patch(
            "django.utils.timezone.now",
            return_value=moment,
        ):
            result = process_controller_ack(
                controller_id=self.controller.pk,
                command_id=command.command_id,
                confirmed_signals=command.desired_state,
            )

        self.assertEqual(result["status"], "ACK")

        self.refresh()

        return result

    def tick(self, moment):

        with patch(
            "django.utils.timezone.now",
            return_value=moment,
        ):
            result = process_transition_tick(
                junction_id=self.junction.pk,
            )

        self.refresh()

        return result

    def test_empty_queue_creates_no_command(self):

        result = self.preempt([])

        self.assertIsNone(result)
        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_normal_vehicle_does_not_activate_emergency(self):

        result = self.preempt([
            self.vehicle(vehicle_type="TRUCK")
        ])

        self.assertIsNone(result)
        self.assertEqual(self.state.mode, "AUTOMATIC")

    def test_emergency_activates_emergency_mode(self):

        command = self.preempt([
            self.vehicle()
        ])

        self.assertIsNotNone(command)
        self.assertEqual(self.state.mode, "EMERGENCY")

    def test_opposing_emergency_requests_safe_transition(self):

        command = self.preempt([
            self.vehicle(direction="EAST")
        ])

        self.assertEqual(command.status, "PENDING")
        self.assertEqual(self.state.transition_phase, "YELLOW")
        self.assertEqual(self.state.transition_target, EAST_WEST)

    def test_actual_signals_not_changed_without_ack(self):

        self.preempt([
            self.vehicle(direction="EAST")
        ])

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

        self.assertEqual(
            self.state.desired_signals["NORTH"],
            "YELLOW",
        )

        self.assertIsNone(
            self.state.transition_deadline
        )

    def test_same_direction_emergency_retains_green(self):

        result = self.preempt([
            self.vehicle(direction="NORTH")
        ])

        self.assertIsNone(result)
        self.assertEqual(self.state.mode, "EMERGENCY")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_minimum_green_duration_bypassed(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            updated_at=timezone.now()
        )

        command = self.preempt([
            self.vehicle(direction="EAST")
        ])

        self.assertIsNotNone(command)
        self.assertEqual(self.state.transition_phase, "YELLOW")

    def test_yellow_timer_cannot_be_bypassed(self):

        command = self.preempt([
            self.vehicle()
        ])

        self.ack(command)

        early_time = (
            self.state.transition_started_at
            + timedelta(seconds=4)
        )

        result = self.tick(early_time)

        self.assertIsNone(result)
        self.assertEqual(self.state.transition_phase, "YELLOW")

    def test_all_red_timer_cannot_be_bypassed(self):

        yellow_command = self.preempt([
            self.vehicle()
        ])

        self.ack(yellow_command)

        yellow_end = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        red_command = self.tick(yellow_end)

        self.ack(
            red_command,
            moment=yellow_end + timedelta(milliseconds=10),
        )

        early_time = (
            self.state.transition_started_at
            + timedelta(seconds=1)
        )

        result = self.tick(early_time)

        self.assertIsNone(result)
        self.assertEqual(self.state.transition_phase, "ALL_RED")
        self.assertEqual(self.state.actual_signals, ALL_RED)

    def test_full_emergency_transition(self):

        yellow_command = self.preempt([
            self.vehicle(direction="EAST")
        ])

        self.ack(yellow_command)

        self.assertEqual(
            self.state.transition_deadline
            - self.state.transition_started_at,
            timedelta(seconds=5),
        )

        yellow_end = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        red_command = self.tick(yellow_end)

        self.assertEqual(
            red_command.desired_state,
            ALL_RED,
        )

        self.ack(
            red_command,
            moment=yellow_end + timedelta(milliseconds=10),
        )

        self.assertEqual(
            self.state.transition_deadline
            - self.state.transition_started_at,
            timedelta(seconds=2),
        )

        red_end = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        green_command = self.tick(red_end)

        self.assertEqual(
            green_command.desired_state,
            EAST_WEST,
        )

        self.assertEqual(
            self.state.actual_signals,
            ALL_RED,
        )

        self.assertEqual(
            self.state.transition_phase,
            "GREEN_PENDING",
        )

        self.ack(
            green_command,
            moment=red_end + timedelta(milliseconds=10),
        )

        self.assertEqual(self.state.actual_signals, EAST_WEST)
        self.assertEqual(self.state.desired_signals, EAST_WEST)
        self.assertEqual(self.state.transition_phase, "IDLE")
        self.assertEqual(self.state.mode, "EMERGENCY")

    def test_multiple_emergencies_select_longest_wait(self):

        command = self.preempt([
            self.vehicle(
                vehicle_id="EM-001",
                direction="NORTH",
                wait=10,
            ),
            self.vehicle(
                vehicle_id="EM-002",
                direction="EAST",
                wait=40,
            ),
        ])

        self.assertIsNotNone(command)
        self.assertEqual(self.state.transition_target, EAST_WEST)

    def test_emergency_overrides_manual_mode(self):

        self.set_mode("MANUAL")

        command = self.preempt([
            self.vehicle()
        ])

        self.assertIsNotNone(command)
        self.assertEqual(self.state.mode, "EMERGENCY")

    def test_degraded_mode_blocks_preemption(self):

        self.set_mode("DEGRADED")

        result = self.preempt([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_fail_safe_mode_blocks_preemption(self):

        self.set_mode("FAIL_SAFE")

        result = self.preempt([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(self.state.mode, "FAIL_SAFE")
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_offline_controller_blocks_preemption(self):

        Controller.objects.filter(
            pk=self.controller.pk,
        ).update(status="OFFLINE")

        result = self.preempt([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_inactive_junction_blocks_preemption(self):

        Junction.objects.filter(
            pk=self.junction.pk,
        ).update(is_active=False)

        result = self.preempt([
            self.vehicle()
        ])

        self.assertIsNone(result)

    def test_pending_command_blocks_preemption(self):

        ControllerCommand.objects.create(
            controller=self.controller,
            command_type="SET_SIGNALS",
            desired_state=NORTH_SOUTH.copy(),
            status="PENDING",
            state_version=self.state.version,
        )

        result = self.preempt([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 1)

    def test_existing_transition_is_not_interrupted(self):

        original_command = request_transition(
            self.junction.pk,
            EAST_WEST,
        )

        self.ack(original_command)

        result = self.preempt([
            self.vehicle(direction="NORTH")
        ])

        self.assertIsNone(result)
        self.assertEqual(self.state.transition_phase, "YELLOW")
        self.assertEqual(self.state.transition_target, EAST_WEST)
        self.assertEqual(ControllerCommand.objects.count(), 1)

    def test_state_divergence_blocks_preemption(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            desired_signals=ALL_RED.copy()
        )

        result = self.preempt([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_initial_all_red_requires_clearance(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            desired_signals=ALL_RED.copy(),
            actual_signals=ALL_RED.copy(),
        )

        command = self.preempt([
            self.vehicle()
        ])

        self.assertEqual(command.desired_state, ALL_RED)
        self.assertEqual(self.state.transition_phase, "ALL_RED")
        self.assertIsNone(self.state.transition_deadline)

    def test_emergency_clear_restores_automatic_mode(self):

        self.preempt([
            self.vehicle(direction="NORTH")
        ])

        self.assertEqual(self.state.mode, "EMERGENCY")

        result = self.preempt([])

        self.assertIsNone(result)
        self.assertEqual(self.state.mode, "AUTOMATIC")

    def test_emergency_clear_does_not_directly_change_signals(self):

        self.preempt([
            self.vehicle(direction="NORTH")
        ])

        self.preempt([])

        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)
        self.assertEqual(self.state.desired_signals, NORTH_SOUTH)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_emergency_activation_audit_created(self):

        self.preempt([
            self.vehicle(direction="NORTH")
        ])

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="EMERGENCY_MODE_ACTIVATED",
            ).exists()
        )

    def test_preemption_audit_created(self):

        command = self.preempt([
            self.vehicle()
        ])

        audit = AuditLog.objects.get(
            junction=self.junction,
            event_type="EMERGENCY_PREEMPTION",
        )

        self.assertEqual(
            audit.payload["command_id"],
            str(command.command_id),
        )

    def test_emergency_clear_audit_created(self):

        self.preempt([
            self.vehicle(direction="NORTH")
        ])

        self.preempt([])

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="EMERGENCY_CLEARED",
            ).exists()
        )

    def test_repeated_preemption_does_not_duplicate_command(self):

        first = self.preempt([
            self.vehicle()
        ])

        second = self.preempt([
            self.vehicle()
        ])

        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(ControllerCommand.objects.count(), 1)

    def test_concurrency_failure_rolls_back_emergency_activation(self):

        original_version = self.state.version

        with patch(
            "apps.junctions.services.emergency_service.request_transition",
            side_effect=ConcurrencyConflict("Simulated conflict"),
        ):
            with self.assertRaises(ConcurrencyConflict):

                self.preempt([
                    self.vehicle()
                ])

        self.refresh()

        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(self.state.version, original_version)
        self.assertEqual(ControllerCommand.objects.count(), 0)

        self.assertFalse(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="EMERGENCY_MODE_ACTIVATED",
            ).exists()
        )

    def test_worker_processes_emergency_before_normal_scheduler(self):

        vehicles = [
            self.vehicle(
                vehicle_id="TRUCK-001",
                direction="NORTH",
                vehicle_type="TRUCK",
                wait=500,
            ),
            self.vehicle(
                vehicle_id="EM-001",
                direction="EAST",
                wait=1,
            ),
        ]

        with patch(
            "apps.junctions.services.emergency_service.get_waiting_vehicles",
            return_value=vehicles,
        ):
            with patch(
                "apps.junctions.services.traffic_worker.process_scheduling_decision"
            ) as normal_scheduler:

                result = run_worker_cycle()

                normal_scheduler.assert_not_called()

        self.refresh()

        self.assertEqual(result["commands_created"], 1)
        self.assertEqual(self.state.mode, "EMERGENCY")
        self.assertEqual(self.state.transition_target, EAST_WEST)
