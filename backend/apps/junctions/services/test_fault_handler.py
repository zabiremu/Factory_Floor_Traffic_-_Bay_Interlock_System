from datetime import timedelta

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
    request_transition,
    process_controller_ack,
    ControllerUnavailable,
)

from .fault_handler import (
    COMMAND_TIMEOUT_SECONDS,
    FaultHandlingError,
    process_controller_nack,
    process_controller_offline,
    process_command_timeout,
    scan_command_timeouts,
)


class FaultHandlerTests(TestCase):

    def setUp(self):
        self.junction = Junction.objects.create(
            code="FAULT-J01",
            name="Fault Test Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="Fault Test Controller",
            status="ONLINE",
        )

        self.command = request_transition(
            self.junction.id,
            EAST_WEST,
        )

    def refresh(self):
        self.state.refresh_from_db()
        self.controller.refresh_from_db()
        self.command.refresh_from_db()

    def expire_command(self):
        ControllerCommand.objects.filter(
            pk=self.command.pk,
        ).update(
            sent_at=timezone.now() - timedelta(
                seconds=COMMAND_TIMEOUT_SECONDS + 1
            )
        )

    def ack(self):
        return process_controller_ack(
            controller_id=self.controller.id,
            command_id=self.command.command_id,
            confirmed_signals=self.command.desired_state,
        )

    def nack(self):
        return process_controller_nack(
            controller_id=self.controller.id,
            command_id=self.command.command_id,
        )

    def test_nack_enters_degraded_mode(self):
        result = self.nack()
        self.refresh()

        self.assertEqual(result["status"], "NACK")
        self.assertEqual(self.command.status, "NACK")
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(self.controller.status, "DEGRADED")

    def test_offline_enters_fail_safe(self):
        process_controller_offline(
            controller_id=self.controller.id,
            command_id=self.command.command_id,
        )

        self.refresh()

        self.assertEqual(self.command.status, "OFFLINE")
        self.assertEqual(self.controller.status, "OFFLINE")
        self.assertEqual(self.state.mode, "FAIL_SAFE")

    def test_timeout_enters_degraded_mode(self):
        self.expire_command()

        process_command_timeout(
            controller_id=self.controller.id,
            command_id=self.command.command_id,
        )

        self.refresh()

        self.assertEqual(self.command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")

    def test_early_timeout_rejected(self):
        with self.assertRaises(FaultHandlingError):
            process_command_timeout(
                controller_id=self.controller.id,
                command_id=self.command.command_id,
            )

        self.refresh()

        self.assertEqual(self.command.status, "PENDING")

    def test_actual_state_preserved_after_fault(self):
        self.nack()
        self.refresh()

        self.assertEqual(
            self.state.desired_signals,
            ALL_RED,
        )

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_fault_clears_transition(self):
        self.nack()
        self.refresh()

        self.assertEqual(self.state.transition_phase, "IDLE")
        self.assertIsNone(self.state.transition_target)
        self.assertIsNone(self.state.transition_started_at)
        self.assertIsNone(self.state.transition_deadline)

    def test_duplicate_fault_is_idempotent(self):
        self.nack()
        self.refresh()

        version = self.state.version

        result = self.nack()
        self.refresh()

        self.assertEqual(result["status"], "DUPLICATE_FAULT")
        self.assertEqual(self.state.version, version)

        self.assertEqual(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="CONTROLLER_NACK",
            ).count(),
            1,
        )

    def test_late_ack_after_timeout_rejected(self):
        self.expire_command()

        process_command_timeout(
            controller_id=self.controller.id,
            command_id=self.command.command_id,
        )

        result = self.ack()
        self.refresh()

        self.assertEqual(result["status"], "ACK_REJECTED")
        self.assertEqual(self.command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)

    def test_expired_ack_detected_without_scanner(self):
        self.expire_command()

        result = self.ack()
        self.refresh()

        self.assertEqual(result["status"], "TIMEOUT")
        self.assertEqual(self.command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")

    def test_new_transition_blocked_after_fault(self):
        self.nack()

        with self.assertRaises(ControllerUnavailable):
            request_transition(
                self.junction.id,
                EAST_WEST,
            )

    def test_timeout_scanner(self):
        self.expire_command()

        results = scan_command_timeouts()
        self.refresh()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["status"], "TIMEOUT")
        self.assertEqual(self.command.status, "TIMEOUT")

    def test_fault_audit_log_created(self):
        self.nack()

        log = AuditLog.objects.get(
            junction=self.junction,
            event_type="CONTROLLER_NACK",
        )

        self.assertEqual(log.severity, "ERROR")

        self.assertFalse(
            log.payload["actual_state_confirmed"]
        )

    def test_invalid_signal_ack_enters_degraded(self):
        invalid = {
            key: "GREEN"
            for key in ALL_RED
        }

        result = process_controller_ack(
            controller_id=self.controller.id,
            command_id=self.command.command_id,
            confirmed_signals=invalid,
        )

        self.refresh()

        self.assertEqual(result["status"], "NACK")
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)
