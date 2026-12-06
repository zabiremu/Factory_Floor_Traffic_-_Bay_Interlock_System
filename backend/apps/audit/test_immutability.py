from django.core.exceptions import ValidationError

from django.db import (
    connection,
    IntegrityError,
    transaction,
)

from django.test import TestCase

from apps.audit.models import AuditLog

from apps.audit.services.database_protection import (
    install_audit_protection,
    get_audit_protection_status,
    UPDATE_TRIGGER,
    DELETE_TRIGGER,
    INSERT_TRIGGER,
)


class AuditImmutabilityTests(TestCase):

    def setUp(self):

        self.audit = AuditLog.objects.create(
            event_type="TEST_EVENT",
            source="TEST",
            severity="INFO",
            description="Original audit description",
            payload={"test": True},
        )

    def test_new_record_creation_allowed(self):

        AuditLog.objects.create(
            event_type="SECOND_EVENT",
            source="TEST",
            severity="INFO",
            description="Second record",
        )

        self.assertEqual(
            AuditLog.objects.count(),
            2,
        )

    def test_read_allowed(self):

        record = AuditLog.objects.get(
            pk=self.audit.pk,
        )

        self.assertEqual(
            record.description,
            "Original audit description",
        )

    def test_existing_instance_update_blocked(self):

        self.audit.description = "Modified"

        with self.assertRaises(ValidationError):

            self.audit.save()

        self.audit.refresh_from_db()

        self.assertEqual(
            self.audit.description,
            "Original audit description",
        )

    def test_instance_delete_blocked(self):

        with self.assertRaises(ValidationError):

            self.audit.delete()

        self.assertTrue(
            AuditLog.objects.filter(
                pk=self.audit.pk,
            ).exists()
        )

    def test_queryset_update_blocked(self):

        with self.assertRaises(ValidationError):

            AuditLog.objects.filter(
                pk=self.audit.pk,
            ).update(
                description="Modified",
            )

    def test_queryset_delete_blocked(self):

        with self.assertRaises(ValidationError):

            AuditLog.objects.filter(
                pk=self.audit.pk,
            ).delete()

    def test_bulk_update_blocked(self):

        self.audit.description = "Modified"

        with self.assertRaises(ValidationError):

            AuditLog.objects.bulk_update(
                [self.audit],
                ["description"],
            )

    def test_bulk_create_allowed(self):

        AuditLog.objects.bulk_create([
            AuditLog(
                event_type="BULK_EVENT",
                source="TEST",
                severity="INFO",
                description="Bulk inserted record",
            )
        ])

        self.assertEqual(
            AuditLog.objects.count(),
            2,
        )

    def test_bulk_conflict_update_blocked(self):

        with self.assertRaises(ValidationError):

            AuditLog.objects.bulk_create(
                [self.audit],
                update_conflicts=True,
                update_fields=["description"],
                unique_fields=["id"],
            )

    def test_original_record_preserved(self):

        with self.assertRaises(ValidationError):

            AuditLog.objects.all().update(
                description="Modified",
            )

        self.audit.refresh_from_db()

        self.assertEqual(
            self.audit.description,
            "Original audit description",
        )


class AuditDatabaseProtectionTests(TestCase):

    def setUp(self):

        if connection.vendor != "sqlite":

            self.skipTest(
                "SQLite-specific protection tests."
            )

        self.audit = AuditLog.objects.create(
            event_type="DATABASE_TEST",
            source="TEST",
            severity="INFO",
            description="Protected record",
        )

        install_audit_protection()

        self.addCleanup(
            self.remove_test_triggers
        )

        self.table = connection.ops.quote_name(
            AuditLog._meta.db_table
        )

    def remove_test_triggers(self):

        with connection.cursor() as cursor:

            for name in (
                UPDATE_TRIGGER,
                DELETE_TRIGGER,
                INSERT_TRIGGER,
            ):

                cursor.execute(
                    f"DROP TRIGGER IF EXISTS {name}"
                )

    def test_all_triggers_installed(self):

        result = get_audit_protection_status()

        self.assertTrue(
            result["fully_protected"]
        )

    def test_installation_is_idempotent(self):

        result = install_audit_protection()

        self.assertTrue(
            result["fully_protected"]
        )

    def test_raw_sql_update_blocked(self):

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                with connection.cursor() as cursor:

                    cursor.execute(
                        f"""
                        UPDATE {self.table}
                        SET description = %s
                        WHERE id = %s
                        """,
                        ["Modified", self.audit.pk],
                    )

        self.audit.refresh_from_db()

        self.assertEqual(
            self.audit.description,
            "Protected record",
        )

    def test_raw_sql_delete_blocked(self):

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                with connection.cursor() as cursor:

                    cursor.execute(
                        f"""
                        DELETE FROM {self.table}
                        WHERE id = %s
                        """,
                        [self.audit.pk],
                    )

        self.assertTrue(
            AuditLog.objects.filter(
                pk=self.audit.pk,
            ).exists()
        )

    def test_raw_sql_replace_blocked(self):

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                with connection.cursor() as cursor:

                    cursor.execute(
                        f"""
                        INSERT OR REPLACE INTO {self.table}
                        (
                            id,
                            junction_id,
                            event_type,
                            source,
                            severity,
                            description,
                            payload,
                            created_at
                        )
                        SELECT
                            id,
                            junction_id,
                            event_type,
                            source,
                            severity,
                            %s,
                            payload,
                            created_at
                        FROM {self.table}
                        WHERE id = %s
                        """,
                        ["Replaced", self.audit.pk],
                    )

        self.audit.refresh_from_db()

        self.assertEqual(
            self.audit.description,
            "Protected record",
        )

    def test_insert_still_allowed(self):

        AuditLog.objects.create(
            event_type="NEW_EVENT",
            source="TEST",
            severity="INFO",
            description="New audit record",
        )

        self.assertEqual(
            AuditLog.objects.count(),
            2,
        )

    def test_select_still_allowed(self):

        record = AuditLog.objects.get(
            pk=self.audit.pk,
        )

        self.assertEqual(
            record.description,
            "Protected record",
        )
