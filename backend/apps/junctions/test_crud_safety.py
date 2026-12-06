from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse

from rest_framework.test import APITestCase

from apps.junctions.models import Junction, JunctionState
from apps.junctions.admin import JunctionStateInline

from apps.controllers.models import (
    Controller,
    ControllerCommand,
)

from apps.junctions.services.signal_state_machine import (
    NORTH_SOUTH,
    ALL_RED,
)


class JunctionCRUDSafetyTests(APITestCase):

    def setUp(self):

        self.operator = get_user_model().objects.create_superuser(
            username="safety_admin",
            password="test-password",
        )

        self.junction = Junction.objects.create(
            code="SAFE-J01",
            name="Safety Junction",
            is_active=True,
        )

        self.state = JunctionState.objects.create(
            junction=self.junction,
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
        )

        self.client.force_authenticate(
            user=self.operator,
        )

        self.list_url = reverse(
            "junction-list-create",
        )

        self.detail_url = reverse(
            "junction-detail",
            args=[self.junction.pk],
        )

    def test_junction_list_available(self):

        response = self.client.get(
            self.list_url,
        )

        self.assertEqual(response.status_code, 200)

    def test_junction_detail_includes_state(self):

        response = self.client.get(
            self.detail_url,
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["state"]["actual_signals"],
            NORTH_SOUTH,
        )

    def test_dynamic_junction_creation(self):

        response = self.client.post(
            self.list_url,
            {
                "code": "SAFE-J02",
                "name": "New Junction",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        junction = Junction.objects.get(
            code="SAFE-J02",
        )

        self.assertEqual(
            junction.state.actual_signals,
            ALL_RED,
        )

    def test_metadata_update_allowed(self):

        response = self.client.patch(
            self.detail_url,
            {"name": "Updated Junction"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.junction.refresh_from_db()

        self.assertEqual(
            self.junction.name,
            "Updated Junction",
        )

    def test_code_change_rejected(self):

        response = self.client.patch(
            self.detail_url,
            {"code": "CHANGED"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_direct_deactivation_rejected(self):

        response = self.client.patch(
            self.detail_url,
            {"is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        self.junction.refresh_from_db()

        self.assertTrue(
            self.junction.is_active,
        )

    def test_direct_signal_update_rejected(self):

        for field in (
            "desired_signals",
            "actual_signals",
            "mode",
            "version",
            "transition_phase",
        ):

            with self.subTest(field=field):

                response = self.client.patch(
                    self.detail_url,
                    {field: "UNSAFE"},
                    format="json",
                )

                self.assertEqual(
                    response.status_code,
                    400,
                )

        self.state.refresh_from_db()

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_nested_state_update_rejected(self):

        response = self.client.patch(
            self.detail_url,
            {
                "state": {
                    "actual_signals": ALL_RED,
                }
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_junction_delete_rejected(self):

        response = self.client.delete(
            self.detail_url,
        )

        self.assertEqual(response.status_code, 405)

        self.assertTrue(
            Junction.objects.filter(
                pk=self.junction.pk,
            ).exists()
        )

    def test_anonymous_read_rejected(self):

        self.client.force_authenticate(user=None)

        response = self.client.get(
            self.list_url,
        )

        self.assertEqual(response.status_code, 401)

    def test_regular_user_write_rejected(self):

        user = get_user_model().objects.create_user(
            username="regular_safety_user",
            password="test-password",
        )

        self.client.force_authenticate(user=user)

        response = self.client.patch(
            self.detail_url,
            {"name": "Unauthorized"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def admin_request(self):

        request = RequestFactory().get("/admin/")

        request.user = self.operator

        return request

    def test_admin_junction_delete_disabled(self):

        model_admin = admin.site._registry[Junction]

        self.assertFalse(
            model_admin.has_delete_permission(
                self.admin_request(),
                self.junction,
            )
        )

    def test_admin_state_inline_read_only(self):

        inline = JunctionStateInline(
            Junction,
            admin.site,
        )

        request = self.admin_request()

        self.assertFalse(
            inline.has_add_permission(
                request,
                self.junction,
            )
        )

        self.assertFalse(
            inline.has_change_permission(
                request,
                self.junction,
            )
        )

        self.assertFalse(
            inline.has_delete_permission(
                request,
                self.junction,
            )
        )

    def test_admin_controller_status_read_only(self):

        model_admin = admin.site._registry[Controller]

        fields = model_admin.get_readonly_fields(
            self.admin_request(),
        )

        self.assertIn("status", fields)
        self.assertIn("last_ack_at", fields)

    def test_admin_command_history_immutable(self):

        model_admin = admin.site._registry[
            ControllerCommand
        ]

        request = self.admin_request()

        self.assertFalse(
            model_admin.has_add_permission(request)
        )

        self.assertFalse(
            model_admin.has_change_permission(request)
        )

        self.assertFalse(
            model_admin.has_delete_permission(request)
        )
