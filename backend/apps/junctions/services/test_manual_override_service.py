from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.junctions.models import Junction, JunctionState
from apps.controllers.models import Controller, ControllerCommand
from apps.audit.models import AuditLog

from .signal_state_machine import NORTH_SOUTH, EAST_WEST

from .scheduling_engine import WaitingVehicle

from .manual_override_service import (
    request_manual_override,
    return_to_automatic,
    ManualOverrideError,
)

from .transition_coordinator import ConcurrencyConflict


class ManualOverrideServiceTests(TestCase):

    def setUp(self):

        self.operator = get_user_model().objects.create_user(
            username="manual_operator",
            password="test-password-123",
            is_staff=True,
        )

        self.junction = Junction.objects.create(
            code="MANUAL-J01",
            name="Manual Test Junction",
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
            name="Manual Test Controller",
            status="ONLINE",
        )

    def request(
        self,
        target="EW",
        version=None,
        actor=None,
        vehicles=None,
        reason="Operator test request",
    ):

        if version is None:
            version = self.state.version

        if actor is None:
            actor = self.operator

        if vehicles is None:
            vehicles = []

        with patch(
            "apps.junctions.services.manual_override_service.get_waiting_vehicles",
            return_value=vehicles,
        ):

            result = request_manual_override(
                junction_id=self.junction.pk,
                target_phase=target,
                expected_version=version,
                actor=actor,
                reason=reason,
            )

        self.state.refresh_from_db()

        return result

    def test_manual_mode_activation(self):

        result = self.request()

        self.assertEqual(
            result["status"],
            "TRANSITION_REQUESTED",
        )

        self.assertEqual(self.state.mode, "MANUAL")
        self.assertEqual(self.state.transition_phase, "YELLOW")
        self.assertEqual(self.state.transition_target, EAST_WEST)

    def test_actual_state_not_directly_changed(self):

        self.request()

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_same_phase_creates_no_command(self):

        result = self.request(target="NS")

        self.assertEqual(
            result["status"],
            "MANUAL_MODE_ACTIVATED",
        )

        self.assertEqual(self.state.mode, "MANUAL")
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_invalid_target_rejected(self):

        with self.assertRaises(ManualOverrideError):
            self.request(target="GREEN")

    def test_stale_version_rejected(self):

        old_version = self.state.version

        self.request(target="NS")

        with self.assertRaises(ConcurrencyConflict):
            self.request(
                target="EW",
                version=old_version,
            )

    def test_emergency_vehicle_blocks_manual_request(self):

        vehicles = [
            WaitingVehicle(
                vehicle_id="EM-001",
                vehicle_type="EMERGENCY",
                direction="EAST",
                waiting_seconds=10,
            )
        ]

        with self.assertRaises(ManualOverrideError):
            self.request(vehicles=vehicles)

    def test_fault_mode_blocks_manual_request(self):

        for mode in ("DEGRADED", "FAIL_SAFE", "EMERGENCY"):

            with self.subTest(mode=mode):

                JunctionState.objects.filter(
                    pk=self.state.pk,
                ).update(mode=mode)

                with self.assertRaises(ManualOverrideError):
                    self.request()

    def test_unauthorized_user_rejected(self):

        user = get_user_model().objects.create_user(
            username="regular_user",
            password="test-password-123",
            is_staff=False,
        )

        with self.assertRaises(ManualOverrideError):
            self.request(actor=user)

    def test_controller_simulator_cannot_override(self):

        user = get_user_model().objects.create_user(
            username="controller_simulator",
            password="test-password-123",
            is_staff=True,
        )

        with self.assertRaises(ManualOverrideError):
            self.request(actor=user)

    def test_reason_required(self):

        with self.assertRaises(ManualOverrideError):
            self.request(reason="   ")

    def test_manual_override_audit_created(self):

        self.request()

        audit = AuditLog.objects.get(
            junction=self.junction,
            event_type="MANUAL_OVERRIDE_REQUESTED",
        )

        self.assertEqual(
            audit.payload["operator_id"],
            self.operator.pk,
        )

        self.assertEqual(
            audit.payload["requested_phase"],
            "EW",
        )

    def test_return_to_automatic(self):

        self.request(target="NS")

        with patch(
            "apps.junctions.services.manual_override_service.get_waiting_vehicles",
            return_value=[],
        ):

            result = return_to_automatic(
                junction_id=self.junction.pk,
                expected_version=self.state.version,
                actor=self.operator,
                reason="Manual operation completed",
            )

        self.state.refresh_from_db()

        self.assertEqual(
            result["status"],
            "AUTOMATIC_MODE_RESTORED",
        )

        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)
        self.assertEqual(ControllerCommand.objects.count(), 0)
