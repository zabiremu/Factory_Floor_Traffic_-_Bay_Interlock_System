import math
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from apps.junctions.services.traffic_worker import (
    run_worker_cycle,
)


class Command(BaseCommand):

    help = "Run the background factory traffic worker."

    def add_arguments(self, parser):

        parser.add_argument(
            "--interval",
            type=float,
            default=1.0,
            help="Polling interval in seconds.",
        )

        parser.add_argument(
            "--once",
            action="store_true",
            help="Execute one worker cycle and exit.",
        )

    def handle(self, *args, **options):

        interval = options["interval"]
        run_once = options["once"]

        if not math.isfinite(interval) or interval <= 0:
            raise CommandError(
                "Polling interval must be finite and greater than zero."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "TRAFFIC WORKER STARTED"
            )
        )

        self.stdout.write(
            f"Polling interval: {interval} second(s)"
        )

        cycle_number = 0

        try:
            while True:

                cycle_number += 1

                try:
                    result = run_worker_cycle()

                    self.stdout.write(
                        f"Cycle {cycle_number} | "
                        f"Junctions: {result['junctions_checked']} | "
                        f"Commands: {result['commands_created']} | "
                        f"Timeouts: {result['timeouts']} | "
                        f"Offline: {result['offline_reconciliations']} | "
                        f"Conflicts: {result['concurrency_conflicts']} | "
                        f"Errors: {result['errors']}"
                    )

                except Exception as exc:

                    self.stderr.write(
                        self.style.ERROR(
                            f"Worker cycle failed: {exc}"
                        )
                    )

                    if run_once:
                        raise CommandError(
                            "Worker cycle failed."
                        ) from exc

                finally:
                    close_old_connections()

                if run_once:
                    if result["errors"]:
                        raise CommandError(
                            "Worker cycle completed with errors."
                        )

                    break

                time.sleep(interval)

        except KeyboardInterrupt:

            self.stdout.write(
                self.style.WARNING(
                    "\nTRAFFIC WORKER STOPPED"
                )
            )
