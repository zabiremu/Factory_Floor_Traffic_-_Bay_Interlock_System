import math
import time

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.db import (
    OperationalError,
    close_old_connections,
)

from apps.controllers.models import Controller

from apps.controllers.services.simulator import (
    SIMULATION_MODES,
    SimulatorError,
    run_simulator_cycle,
    validate_simulation_options,
)

from apps.junctions.services.transition_coordinator import (
    ConcurrencyConflict,
    ControllerUnavailable,
    TransitionCoordinatorError,
)


class Command(BaseCommand):

    help = "Run the simulated traffic hardware controller."

    def add_arguments(self, parser):

        parser.add_argument(
            "--mode",
            choices=sorted(SIMULATION_MODES),
            default="ACK",
        )

        parser.add_argument(
            "--delay",
            type=float,
            default=0,
        )

        parser.add_argument(
            "--interval",
            type=float,
            default=0.5,
        )

        parser.add_argument(
            "--controller-id",
            type=int,
            default=None,
        )

        parser.add_argument(
            "--once",
            action="store_true",
        )

    def handle(self, *args, **options):

        mode = options["mode"]

        delay = options["delay"]

        interval = options["interval"]

        controller_id = options["controller_id"]

        once = options["once"]

        if (
            not math.isfinite(interval)
            or interval <= 0
        ):

            raise CommandError(
                "Interval must be finite and positive."
            )

        try:

            validate_simulation_options(
                mode,
                delay,
            )

        except SimulatorError as exc:

            raise CommandError(str(exc))

        if controller_id is not None:

            if not Controller.objects.filter(
                pk=controller_id,
            ).exists():

                raise CommandError(
                    "Controller does not exist."
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Controller simulator started."
            )
        )

        self.stdout.write(
            f"Mode: {mode}"
        )

        self.stdout.write(
            f"Delay: {delay}s"
        )

        self.stdout.write(
            f"Polling interval: {interval}s"
        )

        self.stdout.write(
            f"Controller ID: {controller_id or 'ALL'}"
        )

        try:

            while True:

                close_old_connections()

                try:

                    result = run_simulator_cycle(
                        mode=mode,
                        delay_seconds=delay,
                        controller_id=controller_id,
                    )

                    self.stdout.write(
                        str(result)
                    )

                except (
                    OperationalError,
                    ConcurrencyConflict,
                    ControllerUnavailable,
                    TransitionCoordinatorError,
                ) as exc:

                    self.stderr.write(
                        self.style.WARNING(
                            f"Simulator cycle failed: {exc}"
                        )
                    )

                    if once:
                        raise CommandError(str(exc))

                finally:

                    close_old_connections()

                if once:
                    break

                time.sleep(interval)

        except KeyboardInterrupt:

            self.stdout.write(
                self.style.SUCCESS(
                    "Controller simulator stopped."
                )
            )
