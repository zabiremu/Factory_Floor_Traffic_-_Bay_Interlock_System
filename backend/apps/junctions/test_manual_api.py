from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.db import OperationalError

from rest_framework.test import APITestCase

from apps.junctions.models import Junction, JunctionState
from apps.controllers.models import Controller, ControllerCommand
from apps.audit.models import AuditLog

from apps.junctions.services.signal_state_machine import (
    NORTH_SOUTH,
    EAST_WEST,
    ALL_RED,
)

from apps.junctions.services.scheduling_engine import (
    WaitingVehicle,
)

from apps.junctions.services.transition_coordinator import (
    ConcurrencyConflict,
)


class ManualOverrideAPITests(APITestCase):

    def setUp(self):

        User = get_user_model()

        self.operator = User.objects.create_user(
            username="api_operator",
            password="test-password-123",
            is_staff=True,
        )

        self.regular_user = User.objects.create_user(
            username="regular_user",
            password="test-password-123",
            is_staff=False,
        )

        self.simulator = User.objects.create_user(
            username="controller_simulator",
            password="test-password-123",
            is_staff=True,
        )

        self.junction = Junction.objects.create(
            code="MANUAL-API-J01",
            name="Manual API Test Junction",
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
            name="Manual API Test Controller",
            status="ONLINE",
        )

        self.manual_url = reverse(
            "junction-manual-override",
            args=[self.junction.pk],
        )

        self.automatic_url = reverse(
            "junction-return-to-automatic",
            args=[self.junction.pk],
        )

        self.client.force_authenticate(
            user=self.operator,
        )

    def refresh(self):

        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def set_mode(self, mode):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(mode=mode)

        self.refresh()

    def payload(self, **overrides):

        data = {
            "target_phase": "EW",
            "expected_version": self.state.version,
            "reason": "Operator requested clearance",
        }

        data.update(overrides)

        return data

    def manual(self, data=None, vehicles=None):

        if data is None:
            data = self.payload()

        if vehicles is None:
            vehicles = []

        with patch(
            "apps.junctions.services.manual_override_service.get_waiting_vehicles",
            return_value=vehicles,
        ):

            response = self.client.post(
                self.manual_url,
                data,
                format="json",
            )

        self.refresh()

        return response

    def automatic(self, data=None, vehicles=None):

        if data is None:
            data = {
                "expected_version": self.state.version,
                "reason": "Manual operation completed",
            }

        if vehicles is None:
            vehicles = []

        with patch(
            "apps.junctions.services.manual_override_service.get_waiting_vehicles",
            return_value=vehicles,
        ):

            response = self.client.post(
                self.automatic_url,
                data,
                format="json",
            )

        self.refresh()

        return response

    def test_anonymous_request_rejected(self):

        self.client.force_authenticate(user=None)

        response = self.manual()

        self.assertEqual(response.status_code, 401)

    def test_regular_user_rejected(self):

        self.client.force_authenticate(
            user=self.regular_user,
        )

        response = self.manual()

        self.assertEqual(response.status_code, 403)

    def test_controller_simulator_rejected(self):

        self.client.force_authenticate(
            user=self.simulator,
        )

        response = self.manual()

        self.assertEqual(response.status_code, 403)

    def test_inactive_operator_rejected(self):

        self.operator.is_active = False
        self.operator.save(update_fields=["is_active"])

        self.client.force_authenticate(
            user=self.operator,
        )

        response = self.manual()

        self.assertEqual(response.status_code, 403)

    def test_valid_transition_request(self):

        response = self.manual()

        self.assertEqual(response.status_code, 202)

        self.assertEqual(
            response.data["status"],
            "TRANSITION_REQUESTED",
        )

        self.assertEqual(self.state.mode, "MANUAL")
        self.assertEqual(self.state.transition_phase, "YELLOW")
        self.assertEqual(self.state.transition_target, EAST_WEST)

    def test_same_phase_manual_activation(self):

        response = self.manual(
            self.payload(target_phase="NS")
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["status"],
            "MANUAL_MODE_ACTIVATED",
        )

        self.assertEqual(self.state.mode, "MANUAL")
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_actual_signals_unchanged_before_ack(self):

        response = self.manual()

        self.assertEqual(response.status_code, 202)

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

    def test_pending_controller_command_created(self):

        response = self.manual()

        self.assertEqual(response.status_code, 202)

        command = ControllerCommand.objects.get(
            controller=self.controller,
        )

        self.assertEqual(command.status, "PENDING")

        self.assertEqual(
            str(command.command_id),
            response.data["command_id"],
        )

        self.assertEqual(
            command.state_version,
            self.state.version,
        )

    def test_invalid_target_rejected(self):

        response = self.manual(
            self.payload(target_phase="GREEN")
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_missing_target_rejected(self):

        data = self.payload()
        del data["target_phase"]

        response = self.manual(data)

        self.assertEqual(response.status_code, 400)

    def test_missing_version_rejected(self):

        data = self.payload()
        del data["expected_version"]

        response = self.manual(data)

        self.assertEqual(response.status_code, 400)

    def test_negative_version_rejected(self):

        response = self.manual(
            self.payload(expected_version=-1)
        )

        self.assertEqual(response.status_code, 400)

    def test_blank_reason_rejected(self):

        response = self.manual(
            self.payload(reason="   ")
        )

        self.assertEqual(response.status_code, 400)

    def test_oversized_reason_rejected(self):

        response = self.manual(
            self.payload(reason="A" * 256)
        )

        self.assertEqual(response.status_code, 400)

    def test_stale_version_rejected(self):

        old_version = self.state.version

        first = self.manual(
            self.payload(target_phase="NS")
        )

        self.assertEqual(first.status_code, 200)

        response = self.manual(
            self.payload(
                expected_version=old_version,
            )
        )

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            response.data["code"],
            "CONCURRENCY_CONFLICT",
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

        response = self.manual(
            vehicles=vehicles,
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(ControllerCommand.objects.count(), 0)

    def test_emergency_mode_blocks_manual_request(self):

        self.set_mode("EMERGENCY")

        response = self.manual()

        self.assertEqual(response.status_code, 409)

    def test_degraded_mode_blocks_manual_request(self):

        self.set_mode("DEGRADED")

        response = self.manual()

        self.assertEqual(response.status_code, 409)

    def test_fail_safe_mode_blocks_manual_request(self):

        self.set_mode("FAIL_SAFE")

        response = self.manual()

        self.assertEqual(response.status_code, 409)

    def test_offline_controller_rejected(self):

        Controller.objects.filter(
            pk=self.controller.pk,
        ).update(status="OFFLINE")

        response = self.manual()

        self.assertEqual(response.status_code, 503)

        self.assertEqual(
            response.data["code"],
            "CONTROLLER_UNAVAILABLE",
        )

    def test_inactive_junction_rejected(self):

        Junction.objects.filter(
            pk=self.junction.pk,
        ).update(is_active=False)

        response = self.manual()

        self.assertEqual(response.status_code, 409)

    def test_unknown_junction_rejected(self):

        url = reverse(
            "junction-manual-override",
            args=[999999],
        )

        response = self.client.post(
            url,
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_pending_command_blocks_manual_request(self):

        ControllerCommand.objects.create(
            controller=self.controller,
            command_type="SET_SIGNALS",
            desired_state=NORTH_SOUTH.copy(),
            status="PENDING",
            state_version=self.state.version,
        )

        response = self.manual()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(ControllerCommand.objects.count(), 1)

    def test_state_divergence_blocks_manual_request(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(
            desired_signals=ALL_RED.copy(),
        )

        response = self.manual()

        self.assertEqual(response.status_code, 409)

    def test_return_to_automatic(self):

        first = self.manual(
            self.payload(target_phase="NS")
        )

        self.assertEqual(first.status_code, 200)

        response = self.automatic()

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["status"],
            "AUTOMATIC_MODE_RESTORED",
        )

        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)

    def test_already_automatic_is_idempotent(self):

        original_version = self.state.version

        response = self.automatic()

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["status"],
            "ALREADY_AUTOMATIC",
        )

        self.assertEqual(
            self.state.version,
            original_version,
        )

    def test_return_automatic_blocked_during_transition(self):

        first = self.manual()

        self.assertEqual(first.status_code, 202)

        response = self.automatic()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.state.mode, "MANUAL")

    def test_return_automatic_blocked_in_fail_safe(self):

        self.set_mode("FAIL_SAFE")

        response = self.automatic()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.state.mode, "FAIL_SAFE")

    def test_manual_audit_persisted(self):

        response = self.manual()

        self.assertEqual(response.status_code, 202)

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

    def test_automatic_restoration_audit_persisted(self):

        self.manual(
            self.payload(target_phase="NS")
        )

        response = self.automatic()

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="AUTOMATIC_MODE_RESTORED",
            ).exists()
        )

    def test_database_error_returns_503(self):

        with patch(
            "apps.junctions.manual_views.request_manual_override",
            side_effect=OperationalError("Database locked"),
        ):

            response = self.manual()

        self.assertEqual(response.status_code, 503)

        self.assertEqual(
            response.data["code"],
            "DATABASE_UNAVAILABLE",
        )

    def test_concurrency_conflict_rolls_back(self):

        original_version = self.state.version

        with patch(
            "apps.junctions.services.manual_override_service.request_transition",
            side_effect=ConcurrencyConflict("Simulated conflict"),
        ):

            response = self.manual()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(self.state.version, original_version)
        self.assertEqual(ControllerCommand.objects.count(), 0)

        self.assertFalse(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="MANUAL_OVERRIDE_REQUESTED",
            ).exists()
        )

    def test_get_method_not_allowed(self):

        response = self.client.get(
            self.manual_url,
        )

        self.assertEqual(response.status_code, 405)

    def test_direct_patch_not_allowed(self):

        response = self.client.patch(
            self.manual_url,
            {
                "actual_signals": EAST_WEST,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 405)

        self.refresh()

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )
