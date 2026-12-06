from django.test import SimpleTestCase

from .transition_coordinator import (
    request_transition,
    process_transition_tick,
    process_controller_ack,
)


class CoordinatorSmokeTests(SimpleTestCase):

    def test_coordinator_functions_available(self):
        self.assertTrue(callable(request_transition))
        self.assertTrue(callable(process_transition_tick))
        self.assertTrue(callable(process_controller_ack))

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

from .transition_coordinator import (
    apply_state_changes,
    ConcurrencyConflict,
    ControllerUnavailable,
    TransitionCoordinatorError,
)


class TransitionCoordinatorTests(TestCase):

    def setUp(self):
        self.junction = Junction.objects.create(
            code="TEST-J01",
            name="Test Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="Test Controller",
            status=Controller.Status.ONLINE,
        )

    def start(self):
        return request_transition(
            self.junction.id,
            EAST_WEST,
        )

    def ack(self, command):
        return process_controller_ack(
            controller_id=self.controller.id,
            command_id=command.command_id,
            confirmed_signals=command.desired_state,
        )

    def refresh(self):
        self.state.refresh_from_db()

    def advance(self):
        self.refresh()

        future = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        with patch(
            "apps.junctions.services.transition_coordinator.timezone.now",
            return_value=future,
        ):
            return process_transition_tick(
                self.junction.id
            )

    def test_command_created(self):
        command = self.start()
        self.refresh()

        self.assertEqual(command.status, "PENDING")
        self.assertEqual(self.state.transition_phase, "YELLOW")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)
        self.assertEqual(command.state_version, self.state.version)
        self.assertIsNone(self.state.transition_deadline)

    def test_no_ack_no_advance(self):
        self.start()

        result = process_transition_tick(
            self.junction.id
        )

        self.assertIsNone(result)

    def test_yellow_timer(self):
        command = self.start()
        self.ack(command)
        self.refresh()

        duration = (
            self.state.transition_deadline
            - self.state.transition_started_at
        ).total_seconds()

        self.assertEqual(duration, 5)

    def test_early_tick_blocked(self):
        command = self.start()
        self.ack(command)
        self.refresh()

        early = (
            self.state.transition_deadline
            - timedelta(seconds=1)
        )

        with patch(
            "apps.junctions.services.transition_coordinator.timezone.now",
            return_value=early,
        ):
            result = process_transition_tick(
                self.junction.id
            )

        self.assertIsNone(result)

    def test_full_transition(self):
        yellow = self.start()
        self.ack(yellow)

        red = self.advance()
        self.assertEqual(red.desired_state, ALL_RED)

        self.ack(red)
        self.refresh()

        duration = (
            self.state.transition_deadline
            - self.state.transition_started_at
        ).total_seconds()

        self.assertEqual(duration, 2)

        green = self.advance()
        self.refresh()

        self.assertEqual(
            self.state.transition_phase,
            "GREEN_PENDING",
        )

        self.assertEqual(
            self.state.actual_signals,
            ALL_RED,
        )

        self.assertEqual(
            green.desired_state,
            EAST_WEST,
        )

        self.ack(green)
        self.refresh()

        self.assertEqual(self.state.transition_phase, "IDLE")
        self.assertEqual(self.state.actual_signals, EAST_WEST)
        self.assertEqual(self.state.desired_signals, EAST_WEST)
        self.assertIsNone(self.state.transition_target)

    def test_duplicate_ack(self):
        command = self.start()
        self.ack(command)
        self.refresh()

        version = self.state.version
        deadline = self.state.transition_deadline

        result = self.ack(command)
        self.refresh()

        self.assertEqual(result["status"], "DUPLICATE_ACK")
        self.assertEqual(self.state.version, version)
        self.assertEqual(self.state.transition_deadline, deadline)

    def test_overlapping_transition_blocked(self):
        self.start()

        with self.assertRaises(TransitionCoordinatorError):
            self.start()

    def test_offline_controller_blocked(self):
        self.controller.status = "OFFLINE"
        self.controller.save()

        with self.assertRaises(ControllerUnavailable):
            self.start()

        self.assertEqual(
            ControllerCommand.objects.count(),
            0,
        )

    def test_stale_version_blocked(self):
        first = JunctionState.objects.get(pk=self.state.pk)
        second = JunctionState.objects.get(pk=self.state.pk)

        apply_state_changes(first, {"mode": "MANUAL"})

        with self.assertRaises(ConcurrencyConflict):
            apply_state_changes(second, {"mode": "EMERGENCY"})

    def test_stale_ack_blocked(self):
        command = self.start()
        self.refresh()

        apply_state_changes(
            self.state,
            {"mode": "MANUAL"},
        )

        with self.assertRaises(ConcurrencyConflict):
            self.ack(command)

    def test_mismatched_ack_blocked(self):
        command = self.start()

        result = process_controller_ack(
            controller_id=self.controller.id,
            command_id=command.command_id,
            confirmed_signals=EAST_WEST,
        )

        self.refresh()
        command.refresh_from_db()
        self.controller.refresh_from_db()

        self.assertEqual(result["status"], "NACK")
        self.assertEqual(command.status, "NACK")
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(self.controller.status, "DEGRADED")
        self.assertEqual(self.state.desired_signals, ALL_RED)
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)
        self.assertIsNone(self.state.transition_deadline)

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="CONTROLLER_NACK",
            ).exists()
        )

    def test_atomic_rollback(self):
        version = self.state.version

        with patch(
            "apps.junctions.services.transition_coordinator.create_audit_log",
            side_effect=RuntimeError("Simulated audit failure"),
        ):
            with self.assertRaises(RuntimeError):
                self.start()

        self.refresh()

        self.assertEqual(self.state.version, version)
        self.assertEqual(self.state.transition_phase, "IDLE")
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_audit_log_created(self):
        command = self.start()
        self.ack(command)

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="TRANSITION_STARTED",
            ).exists()
        )

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="CONTROLLER_ACK",
            ).exists()
        )

