from django.db import connection, transaction

from apps.audit.models import AuditLog


UPDATE_TRIGGER = "audit_log_prevent_update"

DELETE_TRIGGER = "audit_log_prevent_delete"

INSERT_TRIGGER = "audit_log_prevent_replace"


class AuditProtectionError(Exception):
    pass


def require_sqlite():

    if connection.vendor != "sqlite":

        raise AuditProtectionError(
            "Audit protection currently supports SQLite only."
        )


@transaction.atomic
def install_audit_protection():

    require_sqlite()

    table = connection.ops.quote_name(
        AuditLog._meta.db_table
    )

    pk_column = connection.ops.quote_name(
        AuditLog._meta.pk.column
    )

    with connection.cursor() as cursor:

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS
            {UPDATE_TRIGGER}
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Audit history cannot be updated'
                );
            END;
        """)

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS
            {DELETE_TRIGGER}
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Audit history cannot be deleted'
                );
            END;
        """)

        cursor.execute(f"""
            CREATE TRIGGER IF NOT EXISTS
            {INSERT_TRIGGER}
            BEFORE INSERT ON {table}
            WHEN EXISTS (
                SELECT 1
                FROM {table}
                WHERE {pk_column} = NEW.{pk_column}
            )
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Existing audit record cannot be replaced'
                );
            END;
        """)

    return get_audit_protection_status()


def get_audit_protection_status():

    require_sqlite()

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'trigger'
            AND tbl_name = %s
            """,
            [AuditLog._meta.db_table],
        )

        names = {
            row[0]
            for row in cursor.fetchall()
        }

    return {
        "update_protected": UPDATE_TRIGGER in names,
        "delete_protected": DELETE_TRIGGER in names,
        "replace_protected": INSERT_TRIGGER in names,
        "fully_protected": {
            UPDATE_TRIGGER,
            DELETE_TRIGGER,
            INSERT_TRIGGER,
        }.issubset(names),
    }
