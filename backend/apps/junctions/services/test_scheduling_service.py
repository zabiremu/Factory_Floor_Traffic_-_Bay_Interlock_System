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

from .scheduling_service import (
    process_scheduling_decision,
    get_current_phase,
    MIN_GREEN_SECONDS,
)

from .transition_coordinator import (
    request_transition,
    ConcurrencyConflict,
)

from .traffic_worker import run_worker_cycle


class SchedulingServiceTests(TestCase):

    def setUp(self):

        self.junction = Junction.objects.create(
            code="SCHED-J01",
            name="Scheduling Test Junction",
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
            name="Scheduling Test Controller",
            status="ONLINE",
        )

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            updated_at=timezone.now() - timedelta(
                seconds=MIN_GREEN_SECONDS + 5
            )
        )

        self.state.refresh_from_db()

    def refresh(self):
        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def vehicle(
        self,
        vehicle_id="V001",
        vehicle_type="TRUCK",
        direction="EAST",
        wait=30,
    ):
        return WaitingVehicle(
            vehicle_id=vehicle_id,
            vehicle_type=vehicle_type,
            direction=direction,
            waiting_seconds=wait,
        )

    def schedule(self, vehicles):

        with patch(
            "apps.junctions.services.scheduling_service.get_waiting_vehicles",
            return_value=vehicles,
        ):
            result = process_scheduling_decision(
                self.junction.pk
            )

        self.refresh()

        return result

    def set_mode(self, mode):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(mode=mode)

        self.refresh()

    def test_empty_queue_creates_no_command(self):

        result = self.schedule([])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_opposing_queue_requests_transition(self):

        command = self.schedule([
            self.vehicle(direction="EAST")
        ])

        self.assertIsNotNone(command)
        self.assertEqual(command.status, "PENDING")
        self.assertEqual(self.state.transition_phase, "YELLOW")
        self.assertEqual(self.state.transition_target, EAST_WEST)

    def test_scheduler_does_not_directly_change_actual_state(self):

        self.schedule([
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

    def test_current_phase_retained(self):

        result = self.schedule([
            self.vehicle(direction="NORTH")
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)
        self.assertEqual(self.state.transition_phase, "IDLE")

    def test_minimum_green_duration_enforced(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            updated_at=timezone.now()
        )

        result = self.schedule([
            self.vehicle(direction="EAST")
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_starvation_protection_selects_opposing_phase(self):

        vehicles = [
            self.vehicle(
                vehicle_id=f"TRUCK-{index}",
                direction="NORTH",
                wait=10,
            )
            for index in range(20)
        ]

        vehicles.append(
            self.vehicle(
                vehicle_id="EMPLOYEE-001",
                vehicle_type="EMPLOYEE_VEHICLE",
                direction="EAST",
                wait=65,
            )
        )

        command = self.schedule(vehicles)

        self.assertIsNotNone(command)
        self.assertEqual(self.state.transition_target, EAST_WEST)

    def test_manual_mode_blocks_automatic_scheduling(self):

        self.set_mode("MANUAL")

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)

    def test_emergency_mode_blocks_normal_scheduling(self):

        self.set_mode("EMERGENCY")

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)

    def test_degraded_mode_blocks_scheduling(self):

        self.set_mode("DEGRADED")

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)

    def test_fail_safe_mode_blocks_scheduling(self):

        self.set_mode("FAIL_SAFE")

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)

    def test_offline_controller_blocks_scheduling(self):

        Controller.objects.filter(
            pk=self.controller.pk,
        ).update(status="OFFLINE")

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)

    def test_inactive_junction_blocks_scheduling(self):

        Junction.objects.filter(
            pk=self.junction.pk,
        ).update(is_active=False)

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)

    def test_transition_in_progress_blocks_new_decision(self):

        request_transition(
            self.junction.pk,
            EAST_WEST,
        )

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 1)

    def test_pending_command_blocks_scheduling(self):

        ControllerCommand.objects.create(
            controller=self.controller,
            command_type="SET_SIGNALS",
            desired_state=NORTH_SOUTH.copy(),
            status="PENDING",
            state_version=self.state.version,
        )

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 1)

    def test_desired_actual_divergence_blocks_scheduling(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            desired_signals=ALL_RED.copy()
        )

        result = self.schedule([
            self.vehicle()
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_emergency_vehicle_defers_normal_scheduling(self):

        result = self.schedule([
            self.vehicle(
                vehicle_type="EMERGENCY",
                direction="EAST",
            )
        ])

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_initial_all_red_requests_clearance(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            desired_signals=ALL_RED.copy(),
            actual_signals=ALL_RED.copy(),
        )

        command = self.schedule([
            self.vehicle(direction="EAST")
        ])

        self.assertIsNotNone(command)
        self.assertEqual(command.desired_state, ALL_RED)
        self.assertEqual(self.state.transition_phase, "ALL_RED")
        self.assertEqual(self.state.transition_target, EAST_WEST)

    def test_scheduling_decision_creates_audit_log(self):

        command = self.schedule([
            self.vehicle()
        ])

        audit = AuditLog.objects.get(
            junction=self.junction,
            event_type="SCHEDULING_DECISION",
        )

        self.assertEqual(audit.source, "SCHEDULER")

        self.assertEqual(
            audit.payload["command_id"],
            str(command.command_id),
        )

        self.assertEqual(
            audit.payload["selected_phase"],
            "EW",
        )

    def test_scheduling_failure_rolls_back_version(self):

        original_version = self.state.version

        with patch(
            "apps.junctions.services.scheduling_service.request_transition",
            side_effect=ConcurrencyConflict("Simulated conflict"),
        ):
            with self.assertRaises(ConcurrencyConflict):
                self.schedule([
                    self.vehicle()
                ])

        self.refresh()

        self.assertEqual(
            self.state.version,
            original_version,
        )

        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_worker_invokes_automatic_scheduler(self):

        with patch(
            "apps.junctions.services.scheduling_service.get_waiting_vehicles",
            return_value=[
                self.vehicle(direction="EAST")
            ],
        ):
            result = run_worker_cycle()

        self.refresh()

        self.assertEqual(result["commands_created"], 1)
        self.assertEqual(self.state.transition_phase, "YELLOW")

    def test_repeated_worker_cycle_does_not_duplicate_command(self):

        with patch(
            "apps.junctions.services.scheduling_service.get_waiting_vehicles",
            return_value=[
                self.vehicle(direction="EAST")
            ],
        ):
            first = run_worker_cycle()
            second = run_worker_cycle()

        self.assertEqual(first["commands_created"], 1)
        self.assertEqual(second["commands_created"], 0)
        self.assertEqual(ControllerCommand.objects.count(), 1)

    def test_current_phase_detection(self):

        self.assertEqual(
            get_current_phase(NORTH_SOUTH),
            "NS",
        )

        self.assertEqual(
            get_current_phase(EAST_WEST),
            "EW",
        )

        self.assertIsNone(
            get_current_phase(ALL_RED)
        )
