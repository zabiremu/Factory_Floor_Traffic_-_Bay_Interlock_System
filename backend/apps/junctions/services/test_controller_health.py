from django.test import TestCase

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
    process_controller_ack,
    ControllerUnavailable,
)

from .controller_health import (
    mark_controller_offline,
    reconcile_offline_controllers,
)


class ControllerHealthTests(TestCase):

    def setUp(self):
        self.junction = Junction.objects.create(
            code="HEALTH-J01",
            name="Controller Health Test Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="Health Test Controller",
            status="ONLINE",
        )

    def refresh(self):
        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def offline(self):
        return mark_controller_offline(
            controller_id=self.controller.id,
        )

    def test_offline_without_pending_command(self):
        result = self.offline()
        self.refresh()

        self.assertEqual(result["status"], "OFFLINE")
        self.assertEqual(result["affected_commands"], 0)
        self.assertEqual(self.state.mode, "FAIL_SAFE")
        self.assertEqual(self.controller.status, "OFFLINE")

    def test_offline_with_pending_command(self):
        command = request_transition(
            self.junction.id,
            EAST_WEST,
        )

        result = self.offline()

        command.refresh_from_db()
        self.refresh()

        self.assertEqual(result["affected_commands"], 1)
        self.assertEqual(command.status, "OFFLINE")
        self.assertEqual(self.state.mode, "FAIL_SAFE")

    def test_desired_state_becomes_all_red(self):
        self.offline()
        self.refresh()

        self.assertEqual(
            self.state.desired_signals,
            ALL_RED,
        )

    def test_actual_state_is_not_fabricated(self):
        self.offline()
        self.refresh()

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_duplicate_offline_is_idempotent(self):
        self.offline()
        self.refresh()

        version = self.state.version

        result = self.offline()
        self.refresh()

        self.assertEqual(
            result["status"],
            "DUPLICATE_OFFLINE",
        )

        self.assertEqual(
            self.state.version,
            version,
        )

    def test_offline_blocks_new_transition(self):
        self.offline()

        with self.assertRaises(ControllerUnavailable):
            request_transition(
                self.junction.id,
                EAST_WEST,
            )

    def test_reconnect_does_not_clear_fail_safe(self):
        self.offline()

        Controller.objects.filter(
            pk=self.controller.pk,
        ).update(
            status="ONLINE",
        )

        self.refresh()

        self.assertEqual(
            self.state.mode,
            "FAIL_SAFE",
        )

        with self.assertRaises(SignalStateMachineError):
            request_transition(
                self.junction.id,
                EAST_WEST,
            )

    def test_late_ack_after_offline_is_rejected(self):
        command = request_transition(
            self.junction.id,
            EAST_WEST,
        )

        self.offline()

        result = process_controller_ack(
            controller_id=self.controller.id,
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
            "FAIL_SAFE",
        )

    def test_offline_creates_critical_audit_log(self):
        self.offline()

        log = AuditLog.objects.get(
            junction=self.junction,
            event_type="CONTROLLER_CONNECTION_LOST",
        )

        self.assertEqual(log.severity, "CRITICAL")

        self.assertFalse(
            log.payload["actual_state_confirmed"]
        )

    def test_offline_reconciliation(self):
        Controller.objects.filter(
            pk=self.controller.pk,
        ).update(
            status="OFFLINE",
        )

        results = reconcile_offline_controllers()

        self.refresh()

        self.assertEqual(len(results), 1)
        self.assertEqual(self.state.mode, "FAIL_SAFE")
        self.assertEqual(self.state.desired_signals, ALL_RED)

    def test_offline_clears_transition_metadata(self):
        request_transition(
            self.junction.id,
            EAST_WEST,
        )

        self.offline()
        self.refresh()

        self.assertEqual(
            self.state.transition_phase,
            "IDLE",
        )

        self.assertIsNone(self.state.transition_target)
        self.assertIsNone(self.state.transition_deadline)
        self.assertIsNone(self.state.transition_started_at)

    def test_fail_safe_persisted_in_database(self):
        self.offline()

        persisted = JunctionState.objects.get(
            junction_id=self.junction.id,
        )

        self.assertEqual(
            persisted.mode,
            "FAIL_SAFE",
        )

        self.assertEqual(
            persisted.desired_signals,
            ALL_RED,
        )
