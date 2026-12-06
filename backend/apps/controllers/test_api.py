from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from apps.junctions.models import Junction, JunctionState
from apps.controllers.models import Controller, ControllerCommand
from apps.audit.models import AuditLog

from apps.junctions.services.signal_state_machine import (
    NORTH_SOUTH,
    EAST_WEST,
    ALL_RED,
)

from apps.junctions.services.transition_coordinator import (
    request_transition,
)

from apps.junctions.services.fault_handler import (
    COMMAND_TIMEOUT_SECONDS,
)


class ControllerAPITests(APITestCase):

    def setUp(self):

        User = get_user_model()

        self.operator = User.objects.create_user(
            username="test_operator",
            password="test-password-123",
            is_staff=True,
        )

        self.simulator = User.objects.create_user(
            username="controller_simulator",
            password="test-password-123",
            is_staff=True,
        )

        self.normal_user = User.objects.create_user(
            username="normal_user",
            password="test-password-123",
        )

        self.junction = Junction.objects.create(
            code="API-J01",
            name="API Test Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.controller = Controller.objects.create(
            junction=self.junction,
            name="API Test Controller",
            status="ONLINE",
        )

    def authenticate_operator(self):
        self.client.force_authenticate(
            user=self.operator
        )

    def authenticate_simulator(self):
        self.client.force_authenticate(
            user=self.simulator
        )

    def url(self, action):
        return reverse(
            f"controller-{action}",
            args=[self.controller.pk],
        )

    def refresh(self):
        self.state.refresh_from_db()
        self.controller.refresh_from_db()

    def start_command(self):
        return request_transition(
            self.junction.pk,
            EAST_WEST,
        )

    def send_ack(self, command, signals=None):
        return self.client.post(
            self.url("ack"),
            {
                "command_id": str(command.command_id),
                "confirmed_signals": (
                    command.desired_state
                    if signals is None
                    else signals
                ),
            },
            format="json",
        )

    def send_offline(self):
        return self.client.post(
            self.url("offline"),
            {
                "reason": "Simulated connection loss.",
            },
            format="json",
        )

    def test_unauthenticated_request_rejected(self):
        response = self.client.get(
            reverse("controller-list")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_normal_user_forbidden(self):
        self.client.force_authenticate(
            user=self.normal_user
        )

        response = self.client.get(
            reverse("controller-list")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_operator_can_list_controllers(self):
        self.authenticate_operator()

        response = self.client.get(
            reverse("controller-list")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_operator_can_read_controller_details(self):
        self.authenticate_operator()

        response = self.client.get(
            self.url("detail")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["status"],
            "ONLINE",
        )

    def test_operator_cannot_send_ack(self):
        command = self.start_command()

        self.authenticate_operator()

        response = self.send_ack(command)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        command.refresh_from_db()

        self.assertEqual(
            command.status,
            "PENDING",
        )

    def test_simulator_cannot_complete_recovery(self):
        self.authenticate_simulator()

        response = self.client.post(
            self.url("recover"),
            {
                "expected_version": self.state.version,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_direct_controller_update_blocked(self):
        self.authenticate_operator()

        response = self.client.patch(
            self.url("detail"),
            {
                "status": "OFFLINE",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        self.refresh()

        self.assertEqual(
            self.controller.status,
            "ONLINE",
        )

    def test_direct_controller_delete_blocked(self):
        self.authenticate_operator()

        response = self.client.delete(
            self.url("detail")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        self.assertTrue(
            Controller.objects.filter(
                pk=self.controller.pk
            ).exists()
        )

    def test_simulator_can_read_pending_commands(self):
        command = self.start_command()

        self.authenticate_simulator()

        response = self.client.get(
            self.url("commands"),
            {
                "status": "PENDING",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        records = response.data

        if isinstance(records, dict):
            records = records["results"]

        self.assertEqual(len(records), 1)

        self.assertEqual(
            records[0]["command_id"],
            str(command.command_id),
        )

    def test_invalid_command_status_filter(self):
        self.authenticate_operator()

        response = self.client.get(
            self.url("commands"),
            {
                "status": "INVALID",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_uuid_rejected(self):
        self.authenticate_simulator()

        response = self.client.post(
            self.url("ack"),
            {
                "command_id": "invalid-uuid",
                "confirmed_signals": ALL_RED,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_missing_ack_fields_rejected(self):
        self.authenticate_simulator()

        response = self.client.post(
            self.url("ack"),
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_unknown_command_returns_404(self):
        self.authenticate_simulator()

        response = self.client.post(
            self.url("ack"),
            {
                "command_id": str(uuid4()),
                "confirmed_signals": ALL_RED,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_valid_ack_updates_database(self):
        command = self.start_command()

        self.authenticate_simulator()

        response = self.send_ack(command)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["status"],
            "ACK",
        )

        command.refresh_from_db()
        self.refresh()

        self.assertEqual(command.status, "ACK")

        self.assertEqual(
            self.state.actual_signals,
            command.desired_state,
        )

        self.assertIsNotNone(
            self.state.transition_deadline
        )

    def test_duplicate_ack_is_idempotent(self):
        command = self.start_command()

        self.authenticate_simulator()

        self.send_ack(command)
        self.refresh()

        version = self.state.version

        response = self.send_ack(command)
        self.refresh()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["status"],
            "DUPLICATE_ACK",
        )

        self.assertEqual(
            self.state.version,
            version,
        )

    def test_mismatched_ack_enters_degraded_mode(self):
        command = self.start_command()

        self.authenticate_simulator()

        response = self.send_ack(
            command,
            signals=EAST_WEST,
        )

        self.refresh()
        command.refresh_from_db()

        self.assertEqual(
            response.data["status"],
            "NACK",
        )

        self.assertEqual(command.status, "NACK")
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)

    def test_expired_ack_returns_conflict(self):
        command = self.start_command()

        ControllerCommand.objects.filter(
            pk=command.pk,
        ).update(
            sent_at=timezone.now() - timedelta(
                seconds=COMMAND_TIMEOUT_SECONDS + 1
            )
        )

        self.authenticate_simulator()

        response = self.send_ack(command)

        self.refresh()
        command.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

        self.assertEqual(command.status, "TIMEOUT")
        self.assertEqual(self.state.mode, "DEGRADED")

    def test_nack_endpoint_persists_fault(self):
        command = self.start_command()

        self.authenticate_simulator()

        response = self.client.post(
            self.url("nack"),
            {
                "command_id": str(command.command_id),
                "reason": "Simulated controller failure.",
            },
            format="json",
        )

        self.refresh()
        command.refresh_from_db()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(command.status, "NACK")
        self.assertEqual(self.state.mode, "DEGRADED")
        self.assertEqual(self.state.desired_signals, ALL_RED)

    def test_offline_without_pending_command(self):
        self.authenticate_simulator()

        response = self.send_offline()

        self.refresh()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(self.state.mode, "FAIL_SAFE")
        self.assertEqual(self.controller.status, "OFFLINE")
        self.assertEqual(self.state.actual_signals, NORTH_SOUTH)

    def test_reconnect_preserves_fault_mode(self):
        self.authenticate_simulator()

        self.send_offline()

        response = self.client.post(
            self.url("reconnect"),
            {},
            format="json",
        )

        self.refresh()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(self.controller.status, "ONLINE")
        self.assertEqual(self.state.mode, "FAIL_SAFE")

    def test_stale_recovery_feedback_returns_conflict(self):
        self.authenticate_simulator()

        self.send_offline()

        self.client.post(
            self.url("reconnect"),
            {},
            format="json",
        )

        self.refresh()

        response = self.client.post(
            self.url("recovery-feedback"),
            {
                "confirmed_signals": ALL_RED,
                "expected_version": self.state.version - 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_complete_recovery_api_flow(self):
        self.authenticate_simulator()

        self.send_offline()

        self.client.post(
            self.url("reconnect"),
            {},
            format="json",
        )

        self.refresh()

        response = self.client.post(
            self.url("recovery-feedback"),
            {
                "confirmed_signals": ALL_RED,
                "expected_version": self.state.version,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.refresh()
        self.authenticate_operator()

        early_response = self.client.post(
            self.url("recover"),
            {
                "expected_version": self.state.version,
            },
            format="json",
        )

        self.assertEqual(
            early_response.status_code,
            status.HTTP_409_CONFLICT,
        )

        future = (
            self.state.transition_deadline
            + timedelta(milliseconds=1)
        )

        with patch(
            "apps.junctions.services.recovery_service.timezone.now",
            return_value=future,
        ):
            response = self.client.post(
                self.url("recover"),
                {
                    "expected_version": self.state.version,
                },
                format="json",
            )

        self.refresh()

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["status"],
            "RECOVERED",
        )

        self.assertEqual(self.state.mode, "AUTOMATIC")
        self.assertEqual(self.state.actual_signals, ALL_RED)
        self.assertEqual(self.state.desired_signals, ALL_RED)

        self.assertEqual(
            ControllerCommand.objects.count(),
            0,
        )

    def test_ack_creates_audit_event(self):
        command = self.start_command()

        self.authenticate_simulator()

        self.send_ack(command)

        self.assertTrue(
            AuditLog.objects.filter(
                junction=self.junction,
                event_type="CONTROLLER_ACK",
            ).exists()
        )

    def test_command_cannot_be_acknowledged_by_wrong_controller(self):
        command = self.start_command()

        other_junction = Junction.objects.create(
            code="API-J02",
            name="Second Junction",
            is_active=True,
        )

        other_controller = Controller.objects.create(
            junction=other_junction,
            name="Second Controller",
            status="ONLINE",
        )

        self.authenticate_simulator()

        response = self.client.post(
            reverse(
                "controller-ack",
                args=[other_controller.pk],
            ),
            {
                "command_id": str(command.command_id),
                "confirmed_signals": command.desired_state,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        command.refresh_from_db()

        self.assertEqual(command.status, "PENDING")

    def test_basic_authentication_with_valid_credentials(self):
        import base64

        credentials = base64.b64encode(
            b"test_operator:test-password-123"
        ).decode("ascii")

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Basic {credentials}"
        )

        response = self.client.get(
            reverse("controller-list")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_basic_authentication_with_invalid_credentials(self):
        import base64

        credentials = base64.b64encode(
            b"test_operator:wrong-password"
        ).decode("ascii")

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Basic {credentials}"
        )

        response = self.client.get(
            reverse("controller-list")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
