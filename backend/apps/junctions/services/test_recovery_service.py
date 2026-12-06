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
    SignalStateMachineError,
)

from .transition_coordinator import (
    request_transition,
    process_transition_tick,
    ConcurrencyConflict,
)

from .controller_health import mark_controller_offline

from .recovery_service import (
    RecoveryError,
    register_controller_reconnection,
    confirm_recovery_all_red,
    complete_recovery,
)


class RecoveryServiceTests(TestCase):

    def setUp(self):
        self.junction = Junction.objects.create(
            code="RECOVERY-J01",
            name="Recovery Test Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="Recovery Test Controller",
            status="ONLINE",
        )

        mark_controller_offline(
            self.controller.id
        )

        self.refresh()

    def refresh(self):
        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def reconnect(self):
        result = register_controller_reconnection(
            self.controller.id
        )

        self.refresh()

        return result

    def confirm(self):
        result = confirm_recovery_all_red(
            controller_id=self.controller.id,
            confirmed_signals=ALL_RED.copy(),
            expected_version=self.state.version,
        )

        self.refresh()

        return result

    def finish(self, seconds=2):
        future = (
            self.state.transition_started_at
            + timedelta(seconds=seconds)
        )

        with patch(
            "apps.junctions.services.recovery_service.timezone.now",
            return_value=future,
        ):
            result = complete_recovery(
                junction_id=self.junction.id,
                expected_version=self.state.version,
            )

        self.refresh()

        return result

    def test_reconnect_preserves_fail_safe(self):
        self.reconnect()

        self.assertEqual(self.controller.status, "ONLINE")
        self.assertEqual(self.state.mode, "FAIL_SAFE")

    def test_reconnect_does_not_fabricate_actual_state(self):
        self.reconnect()

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_recovery_without_confirmation_blocked(self):
        self.reconnect()

        with self.assertRaises(RecoveryError):
            complete_recovery(
                self.junction.id,
                self.state.version,
            )

    def test_offline_confirmation_blocked(self):
        with self.assertRaises(RecoveryError):
            self.confirm()

    def test_non_red_feedback_rejected(self):
        self.reconnect()

        with self.assertRaises(RecoveryError):
            confirm_recovery_all_red(
                controller_id=self.controller.id,
                confirmed_signals=EAST_WEST,
                expected_version=self.state.version,
            )

    def test_all_red_confirmation_starts_clearance(self):
        self.reconnect()
        self.confirm()

        self.assertEqual(self.state.actual_signals, ALL_RED)
        self.assertEqual(self.state.mode, "FAIL_SAFE")

        duration = (
            self.state.transition_deadline
            - self.state.transition_started_at
        ).total_seconds()

        self.assertEqual(duration, 2)

    def test_early_recovery_blocked(self):
        self.reconnect()
        self.confirm()

        with self.assertRaises(RecoveryError):
            self.finish(seconds=1)

    def test_complete_safe_recovery(self):
        self.reconnect()
        self.confirm()

        result = self.finish()

        self.assertEqual(result["status"], "RECOVERED")
        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(self.state.transition_phase, "IDLE")
        self.assertEqual(self.state.actual_signals, ALL_RED)
        self.assertEqual(self.state.desired_signals, ALL_RED)
        self.assertIsNone(self.state.transition_deadline)

    def test_stale_recovery_feedback_rejected(self):
        self.reconnect()

        with self.assertRaises(ConcurrencyConflict):
            confirm_recovery_all_red(
                controller_id=self.controller.id,
                confirmed_signals=ALL_RED,
                expected_version=self.state.version - 1,
            )

    def test_normal_transition_blocked_during_recovery(self):
        self.reconnect()
        self.confirm()

        with self.assertRaises(SignalStateMachineError):
            request_transition(
                self.junction.id,
                EAST_WEST,
            )

    def test_normal_tick_cannot_advance_recovery(self):
        self.reconnect()
        self.confirm()

        future = (
            self.state.transition_deadline
            + timedelta(seconds=1)
        )

        with patch(
            "apps.junctions.services.transition_coordinator.timezone.now",
            return_value=future,
        ):
            result = process_transition_tick(
                self.junction.id
            )

        self.assertIsNone(result)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_expired_recovery_feedback_rejected(self):
        self.reconnect()
        self.confirm()

        with self.assertRaises(RecoveryError):
            self.finish(seconds=11)

    def test_recovery_creates_audit_history(self):
        self.reconnect()
        self.confirm()
        self.finish()

        for event in [
            "CONTROLLER_RECONNECTED",
            "RECOVERY_ALL_RED_CONFIRMED",
            "RECOVERY_COMPLETED",
        ]:
            self.assertTrue(
                AuditLog.objects.filter(
                    junction=self.junction,
                    event_type=event,
                ).exists()
            )

    def test_connection_loss_invalidates_recovery(self):
        self.reconnect()
        self.confirm()

        mark_controller_offline(
            self.controller.id
        )

        self.refresh()

        self.assertEqual(self.state.mode, "FAIL_SAFE")
        self.assertIsNone(self.state.transition_deadline)

        with self.assertRaises(RecoveryError):
            complete_recovery(
                self.junction.id,
                self.state.version,
            )

    def test_no_green_command_created_by_recovery(self):
        self.reconnect()
        self.confirm()
        self.finish()

        self.assertEqual(
            ControllerCommand.objects.count(),
            0,
        )

    def test_normal_transition_available_after_recovery(self):
        self.reconnect()
        self.confirm()
        self.finish()

        command = request_transition(
            self.junction.id,
            EAST_WEST,
        )

        self.assertEqual(command.desired_state, ALL_RED)
        self.assertEqual(command.status, "PENDING")
