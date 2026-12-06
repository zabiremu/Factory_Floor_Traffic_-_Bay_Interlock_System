
from django.db import models
from apps.junctions.models import Junction
import uuid
class Controller(models.Model):

    class Status(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        OFFLINE = "OFFLINE", "Offline"
        DEGRADED = "DEGRADED", "Degraded"

    junction = models.OneToOneField(
        Junction,
        on_delete=models.CASCADE,
        related_name="controller"
    )

    name = models.CharField(max_length=100)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OFFLINE
    )

    last_ack_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.status}"


class ControllerCommand(models.Model):

    class CommandStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACK = "ACK", "Acknowledged"
        NACK = "NACK", "Rejected"
        OFFLINE = "OFFLINE", "Offline"
        TIMEOUT = "TIMEOUT", "Timeout"

    controller = models.ForeignKey(
        Controller,
        on_delete=models.CASCADE,
        related_name="commands"
    )

    command_id = models.UUIDField(
    default=uuid.uuid4,
    unique=True,
    editable=False
)

    command_type = models.CharField(max_length=50)

    desired_state = models.JSONField()

    state_version = models.PositiveIntegerField(
        null=True,
        blank=True,
        db_index=True,
    )

    status = models.CharField(
        max_length=20,
        choices=CommandStatus.choices,
        default=CommandStatus.PENDING
    )

    sent_at = models.DateTimeField(auto_now_add=True)

    acknowledged_at = models.DateTimeField(
        null=True,
        blank=True
    )

    response_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self):
        return f"{self.command_type} - {self.status}"
