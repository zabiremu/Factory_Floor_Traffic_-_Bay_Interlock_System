
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.junctions.models import Junction


class SignalState(models.Model):

    class SignalColor(models.TextChoices):
        RED = "RED", "Red"
        YELLOW = "YELLOW", "Yellow"
        GREEN = "GREEN", "Green"

    class SignalMode(models.TextChoices):
        AUTOMATIC = "AUTOMATIC", "Automatic"
        MANUAL = "MANUAL", "Manual"
        EMERGENCY = "EMERGENCY", "Emergency"
        DEGRADED = "DEGRADED", "Degraded"
        FAIL_SAFE = "FAIL_SAFE", "Fail Safe"

    class TransitionPhase(models.TextChoices):
        IDLE = "IDLE", "Idle"
        YELLOW = "YELLOW", "Yellow Clearance"
        ALL_RED = "ALL_RED", "All Red Clearance"

    def default_signals():
        return {
            "NORTH": "RED",
            "SOUTH": "RED",
            "EAST": "RED",
            "WEST": "RED",
        }

    junction = models.OneToOneField(
        Junction,
        on_delete=models.CASCADE,
        related_name="signal_state",
    )

    desired_signals = models.JSONField(
        default=default_signals
    )

    actual_signals = models.JSONField(
        default=default_signals
    )

    mode = models.CharField(
        max_length=20,
        choices=SignalMode.choices,
        default=SignalMode.FAIL_SAFE,
    )

    transition_phase = models.CharField(
        max_length=20,
        choices=TransitionPhase.choices,
        default=TransitionPhase.IDLE,
    )

    transition_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    version = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()

        directions = {"NORTH", "SOUTH", "EAST", "WEST"}

        for field_name in ("desired_signals", "actual_signals"):
            signals = getattr(self, field_name)

            if not isinstance(signals, dict):
                raise ValidationError({
                    field_name: "Signal state must be a dictionary."
                })

            if set(signals.keys()) != directions:
                raise ValidationError({
                    field_name: "All four directions are required."
                })

            invalid_colors = (
                set(signals.values())
                - set(self.SignalColor.values)
            )

            if invalid_colors:
                raise ValidationError({
                    field_name: f"Invalid signal colors: {invalid_colors}"
                })

        for field_name in ("desired_signals", "actual_signals"):
            signals = getattr(self, field_name)

            if (
                signals["NORTH"] == "GREEN"
                and signals["SOUTH"] == "GREEN"
            ):
                raise ValidationError({
                    field_name: "NORTH and SOUTH cannot both be GREEN."
                })

            if (
                signals["EAST"] == "GREEN"
                and signals["WEST"] == "GREEN"
            ):
                raise ValidationError({
                    field_name: "EAST and WEST cannot both be GREEN."
                })

    def __str__(self):
        return f"Signal State - Junction {self.junction_id}"
