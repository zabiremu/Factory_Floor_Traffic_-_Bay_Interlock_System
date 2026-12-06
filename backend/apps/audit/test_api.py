import base64

from datetime import timedelta

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from rest_framework.test import APITestCase

from apps.audit.models import AuditLog
from apps.junctions.models import Junction


class AuditLogAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.operator = User.objects.create_user(
            username="audit_operator",
            password="test-password-123",
            is_staff=True,
        )

        cls.regular_user = User.objects.create_user(
            username="regular_user",
            password="test-password-123",
        )

        cls.simulator = User.objects.create_user(
            username="controller_simulator",
            password="test-password-123",
            is_staff=True,
        )

        cls.junction1 = Junction.objects.create(
            code="AUDIT-J01",
            name="Audit Junction One",
            is_active=True,
        )

        cls.junction2 = Junction.objects.create(
            code="AUDIT-J02",
            name="Audit Junction Two",
            is_active=True,
        )

        cls.audit1 = AuditLog.objects.create(
            junction=cls.junction1,
            event_type="CONTROLLER_ACK",
            source="TRANSITION_COORDINATOR",
            severity="INFO",
            description="Controller acknowledged command",
            payload={"version": 1},
        )

        cls.audit2 = AuditLog.objects.create(
            junction=cls.junction1,
            event_type="CONTROLLER_TIMEOUT",
            source="TRANSITION_COORDINATOR",
            severity="ERROR",
            description="Controller acknowledgement timeout",
        )

        cls.audit3 = AuditLog.objects.create(
            junction=cls.junction2,
            event_type="CONTROLLER_CONNECTION_LOST",
            source="SYSTEM",
            severity="CRITICAL",
            description="Controller disconnected",
        )

        cls.audit4 = AuditLog.objects.create(
            event_type="SYSTEM_STARTED",
            source="SYSTEM",
            severity="INFO",
            description="System initialized",
        )

    def setUp(self):

        self.client.force_authenticate(
            user=self.operator,
        )

        self.list_url = reverse(
            "audit-log-list",
        )

        self.detail_url = reverse(
            "audit-log-detail",
            args=[self.audit1.pk],
        )

    def get_logs(self, **filters):

        return self.client.get(
            self.list_url,
            filters,
        )

    def create_extra_logs(self, count):

        AuditLog.objects.bulk_create([
            AuditLog(
                event_type="PAGINATION_TEST",
                source="TEST",
                severity="INFO",
                description=f"Audit record {i}",
            )
            for i in range(count)
        ])

    # Authentication and authorization

    def test_anonymous_access_rejected(self):

        self.client.force_authenticate(user=None)

        response = self.get_logs()

        self.assertEqual(response.status_code, 401)

    def test_regular_user_rejected(self):

        self.client.force_authenticate(
            user=self.regular_user,
        )

        response = self.get_logs()

        self.assertEqual(response.status_code, 403)

    def test_simulator_access_rejected(self):

        self.client.force_authenticate(
            user=self.simulator,
        )

        response = self.get_logs()

        self.assertEqual(response.status_code, 403)

    def test_operator_access_allowed(self):

        response = self.get_logs()

        self.assertEqual(response.status_code, 200)

    def test_real_basic_authentication(self):

        self.client.force_authenticate(user=None)

        credentials = base64.b64encode(
            b"audit_operator:test-password-123"
        ).decode("ascii")

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Basic {credentials}"
        )

        response = self.get_logs()

        self.assertEqual(response.status_code, 200)

    # List and detail API

    def test_audit_list_returns_records(self):

        response = self.get_logs()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 4)

    def test_audit_detail_returns_record(self):

        response = self.client.get(
            self.detail_url,
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["event_type"],
            "CONTROLLER_ACK",
        )

        self.assertEqual(
            response.data["junction_code"],
            "AUDIT-J01",
        )

    def test_unknown_audit_record_returns_404(self):

        url = reverse(
            "audit-log-detail",
            args=[999999],
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_newest_records_returned_first(self):

        response = self.get_logs()

        ids = [
            item["id"]
            for item in response.data["results"]
        ]

        self.assertEqual(
            ids,
            [
                self.audit4.pk,
                self.audit3.pk,
                self.audit2.pk,
                self.audit1.pk,
            ],
        )

    def test_nullable_junction_supported(self):

        url = reverse(
            "audit-log-detail",
            args=[self.audit4.pk],
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["junction"])
        self.assertIsNone(response.data["junction_code"])

    # Filtering and validation

    def test_filter_by_junction(self):

        response = self.get_logs(
            junction=self.junction1.pk,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

    def test_filter_by_severity(self):

        response = self.get_logs(
            severity="CRITICAL",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

        self.assertEqual(
            response.data["results"][0]["id"],
            self.audit3.pk,
        )

    def test_filter_by_event_type(self):

        response = self.get_logs(
            event_type="CONTROLLER_ACK",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_filter_by_source(self):

        response = self.get_logs(
            source="SYSTEM",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

    def test_combined_filters(self):

        response = self.get_logs(
            junction=self.junction1.pk,
            severity="ERROR",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

        self.assertEqual(
            response.data["results"][0]["id"],
            self.audit2.pk,
        )

    def test_invalid_junction_filter_rejected(self):

        response = self.get_logs(
            junction="invalid",
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_severity_rejected(self):

        response = self.get_logs(
            severity="UNKNOWN",
        )

        self.assertEqual(response.status_code, 400)

    def test_valid_date_range(self):

        now = timezone.now()

        response = self.get_logs(
            date_from=(
                now - timedelta(days=1)
            ).isoformat(),
            date_to=(
                now + timedelta(days=1)
            ).isoformat(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 4)

    def test_invalid_date_range_rejected(self):

        now = timezone.now()

        response = self.get_logs(
            date_from=now.isoformat(),
            date_to=(
                now - timedelta(days=1)
            ).isoformat(),
        )

        self.assertEqual(response.status_code, 400)

    def test_no_matching_records(self):

        response = self.get_logs(
            event_type="NON_EXISTENT_EVENT",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    # Pagination

    def test_default_page_size(self):

        self.create_extra_logs(60)

        response = self.get_logs()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 64)

        self.assertEqual(
            len(response.data["results"]),
            50,
        )

        self.assertIsNotNone(response.data["next"])

    def test_custom_page_size(self):

        response = self.get_logs(
            page_size=2,
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            len(response.data["results"]),
            2,
        )

    def test_maximum_page_size_enforced(self):

        self.create_extra_logs(210)

        response = self.get_logs(
            page_size=1000,
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            len(response.data["results"]),
            200,
        )

    def test_second_page(self):

        response = self.get_logs(
            page=2,
            page_size=2,
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            len(response.data["results"]),
            2,
        )

        self.assertIsNotNone(
            response.data["previous"],
        )

    # Mutation protection

    def test_post_not_allowed(self):

        response = self.client.post(
            self.list_url,
            {"event_type": "FAKE_EVENT"},
            format="json",
        )

        self.assertEqual(response.status_code, 405)
        self.assertEqual(AuditLog.objects.count(), 4)

    def test_put_not_allowed(self):

        response = self.client.put(
            self.detail_url,
            {"description": "Modified"},
            format="json",
        )

        self.assertEqual(response.status_code, 405)

    def test_patch_not_allowed(self):

        response = self.client.patch(
            self.detail_url,
            {"description": "Modified"},
            format="json",
        )

        self.assertEqual(response.status_code, 405)

    def test_delete_not_allowed(self):

        response = self.client.delete(
            self.detail_url,
        )

        self.assertEqual(response.status_code, 405)

        self.assertTrue(
            AuditLog.objects.filter(
                pk=self.audit1.pk,
            ).exists()
        )

    def test_original_record_preserved(self):

        self.client.patch(
            self.detail_url,
            {
                "description": "Tampered",
                "severity": "CRITICAL",
                "payload": {"version": 999},
            },
            format="json",
        )

        record = AuditLog.objects.get(
            pk=self.audit1.pk,
        )

        self.assertEqual(
            record.description,
            "Controller acknowledged command",
        )

        self.assertEqual(record.severity, "INFO")

        self.assertEqual(
            record.payload,
            {"version": 1},
        )

    # Django admin protection

    def get_admin_request(self):

        request = RequestFactory().get("/admin/")

        request.user = self.operator

        return request

    def test_admin_add_disabled(self):

        model_admin = admin.site._registry[AuditLog]

        self.assertFalse(
            model_admin.has_add_permission(
                self.get_admin_request(),
            )
        )

    def test_admin_change_disabled(self):

        model_admin = admin.site._registry[AuditLog]

        self.assertFalse(
            model_admin.has_change_permission(
                self.get_admin_request(),
                self.audit1,
            )
        )

    def test_admin_delete_disabled(self):

        model_admin = admin.site._registry[AuditLog]

        self.assertFalse(
            model_admin.has_delete_permission(
                self.get_admin_request(),
                self.audit1,
            )
        )
