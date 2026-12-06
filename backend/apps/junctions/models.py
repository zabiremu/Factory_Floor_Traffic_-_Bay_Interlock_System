
from django.db import models


def default_signals():
    return {
        "NORTH": "RED",
        "SOUTH": "RED",
        "EAST": "RED",
        "WEST": "RED",
    }


class Junction(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "Junction"
        verbose_name_plural = "Junctions"

    def __str__(self):
        return f"{self.code} - {self.name}"


class JunctionState(models.Model):

    class Mode(models.TextChoices):
        AUTOMATIC = "AUTOMATIC", "Automatic"
        MANUAL = "MANUAL", "Manual"
        EMERGENCY = "EMERGENCY", "Emergency"
        DEGRADED = "DEGRADED", "Degraded"
        FAIL_SAFE = "FAIL_SAFE", "Fail Safe"

    class TransitionPhase(models.TextChoices):
        IDLE = "IDLE", "Idle"
        YELLOW = "YELLOW", "Yellow"
        ALL_RED = "ALL_RED", "All Red"
        GREEN_PENDING = "GREEN_PENDING", "Green Pending"

    junction = models.OneToOneField(
        Junction,
        on_delete=models.CASCADE,
        related_name="state"
    )

    desired_signals = models.JSONField(default=default_signals)
    actual_signals = models.JSONField(default=default_signals)

    mode = models.CharField(
        max_length=20,
        choices=Mode.choices,
        default=Mode.AUTOMATIC
    )

    transition_phase = models.CharField(
        max_length=20,
        choices=TransitionPhase.choices,
        default=TransitionPhase.IDLE
    )

    transition_started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    transition_deadline = models.DateTimeField(
        null=True,
        blank=True
    )

    transition_target = models.JSONField(
        null=True,
        blank=True
    )

    version = models.PositiveIntegerField(default=0)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.junction.code} - {self.mode}"
