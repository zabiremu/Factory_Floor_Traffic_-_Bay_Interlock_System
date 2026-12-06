from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework.test import APITestCase

from apps.controllers.models import Controller
from apps.junctions.models import Junction, JunctionState

from apps.junctions.services.signal_state_machine import (
    NORTH_SOUTH,
)


class JunctionCommandAPITests(APITestCase):

    def setUp(self):

        self.junction = Junction.objects.create(
            code="CMD-J01",
            name="Command API Junction",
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
            name="Command API Controller",
            status="ONLINE",
        )

        self.operator = get_user_model().objects.create_user(
            username="command_operator",
            password="test-password",
            is_staff=True,
        )

        self.client.force_authenticate(
            user=self.operator,
        )

        self.url = reverse(
            "junction-command",
            args=[self.junction.pk],
        )

    def payload(self, **overrides):

        data = {
            "command_type": "MANUAL_GREEN_REQUEST",
            "target_phase": "EW",
            "expected_version": self.state.version,
            "reason": "Test operator command",
        }

        data.update(overrides)

        return data

    def submit(self, data=None):

        if data is None:
            data = self.payload()

        with patch(
            "apps.junctions.services.manual_override_service.get_waiting_vehicles",
            return_value=[],
        ):

            response = self.client.post(
                self.url,
                data,
                format="json",
            )

        self.state.refresh_from_db()

        return response

    def test_manual_green_request(self):

        response = self.submit()

        self.assertEqual(response.status_code, 202)
        self.assertEqual(self.state.mode, "MANUAL")

        self.assertEqual(
            self.state.transition_phase,
            "YELLOW",
        )

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_return_to_automatic(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(mode="MANUAL")

        response = self.submit({
            "command_type": "RETURN_TO_AUTOMATIC",
            "expected_version": self.state.version,
            "reason": "Restore automatic",
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.state.mode, "AUTOMATIC")

    def test_unknown_command_rejected(self):

        response = self.submit(
            self.payload(command_type="SET_SIGNALS")
        )

        self.assertEqual(response.status_code, 400)

    def test_missing_target_rejected(self):

        data = self.payload()
        data.pop("target_phase")

        response = self.submit(data)

        self.assertEqual(response.status_code, 400)

    def test_invalid_target_rejected(self):

        response = self.submit(
            self.payload(target_phase="ALL_GREEN")
        )

        self.assertEqual(response.status_code, 400)

    def test_direct_state_fields_rejected(self):

        fields = [
            "desired_signals",
            "actual_signals",
            "mode",
            "version",
            "transition_phase",
            "transition_deadline",
            "transition_target",
        ]

        initial_version = self.state.version

        for field in fields:

            with self.subTest(field=field):

                response = self.submit(
                    self.payload(**{field: "INVALID"})
                )

                self.assertEqual(
                    response.status_code,
                    400,
                )

                self.assertEqual(
                    self.state.version,
                    initial_version,
                )

    def test_return_with_target_rejected(self):

        response = self.submit(
            self.payload(
                command_type="RETURN_TO_AUTOMATIC",
            )
        )

        self.assertEqual(response.status_code, 400)

    def test_stale_version_rejected(self):

        response = self.submit(
            self.payload(
                expected_version=self.state.version + 1,
            )
        )

        self.assertEqual(response.status_code, 409)

    def test_anonymous_access_rejected(self):

        self.client.force_authenticate(user=None)

        response = self.submit()

        self.assertEqual(response.status_code, 401)

    def test_regular_user_rejected(self):

        user = get_user_model().objects.create_user(
            username="regular_command_user",
            password="test-password",
        )

        self.client.force_authenticate(user=user)

        response = self.submit()

        self.assertEqual(response.status_code, 403)

    def test_simulator_rejected(self):

        user = get_user_model().objects.create_user(
            username="controller_simulator",
            password="test-password",
            is_staff=True,
        )

        self.client.force_authenticate(user=user)

        response = self.submit()

        self.assertEqual(response.status_code, 403)

    def test_get_not_allowed(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

    def test_missing_reason_rejected(self):

        data = self.payload()
        data.pop("reason")

        response = self.submit(data)

        self.assertEqual(response.status_code, 400)

    def test_missing_version_rejected(self):

        data = self.payload()
        data.pop("expected_version")

        response = self.submit(data)

        self.assertEqual(response.status_code, 400)

    def test_fault_mode_blocks_command(self):

        JunctionState.objects.filter(
            pk=self.state.pk,
        ).update(mode="FAIL_SAFE")

        response = self.submit()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.state.mode, "FAIL_SAFE")
