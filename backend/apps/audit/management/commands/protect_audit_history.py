from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from apps.audit.services.database_protection import (
    install_audit_protection,
    get_audit_protection_status,
    AuditProtectionError,
)


class Command(BaseCommand):

    help = "Install or inspect SQLite audit history protection."

    def add_arguments(self, parser):

        parser.add_argument(
            "--status",
            action="store_true",
            help="Inspect protection without modifying the database.",
        )

    def handle(self, *args, **options):

        try:

            if options["status"]:

                result = get_audit_protection_status()

            else:

                result = install_audit_protection()

        except AuditProtectionError as exc:

            raise CommandError(str(exc))

        for name, enabled in result.items():

            message = f"{name}: {enabled}"

            if enabled:

                self.stdout.write(
                    self.style.SUCCESS(message)
                )

            else:

                self.stdout.write(
                    self.style.WARNING(message)
                )
