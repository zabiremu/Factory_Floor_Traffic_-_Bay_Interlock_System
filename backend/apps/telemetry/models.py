
import uuid

from django.db import models
from apps.junctions.models import Junction


class VehicleEvent(models.Model):

    class EventType(models.TextChoices):
        VEHICLE_ARRIVED = "VEHICLE_ARRIVED", "Vehicle Arrived"
        VEHICLE_CLEARED = "VEHICLE_CLEARED", "Vehicle Cleared"

    class VehicleType(models.TextChoices):
        EMERGENCY = "EMERGENCY", "Emergency"
        TRUCK = "TRUCK", "Truck"
        FORKLIFT = "FORKLIFT", "Forklift"
        EMPLOYEE_VEHICLE = "EMPLOYEE_VEHICLE", "Employee Vehicle"

    event_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    junction = models.ForeignKey(
        Junction,
        on_delete=models.CASCADE,
        related_name="vehicle_events"
    )

    vehicle_id = models.CharField(max_length=100)

    vehicle_type = models.CharField(
        max_length=30,
        choices=VehicleType.choices
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices
    )

    direction = models.CharField(max_length=10)

    sequence_no = models.PositiveIntegerField()

    timestamp = models.DateTimeField()

    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]
        indexes = [
            models.Index(fields=["junction", "received_at"]),
            models.Index(fields=["vehicle_id", "sequence_no"]),
        ]

    def __str__(self):
        return f"{self.event_type} - {self.vehicle_id}"


class VehicleQueue(models.Model):

    class VehicleType(models.TextChoices):
        EMERGENCY = "EMERGENCY", "Emergency"
        TRUCK = "TRUCK", "Truck"
        FORKLIFT = "FORKLIFT", "Forklift"
        EMPLOYEE_VEHICLE = "EMPLOYEE_VEHICLE", "Employee Vehicle"

    class Direction(models.TextChoices):
        NORTH = "NORTH", "North"
        SOUTH = "SOUTH", "South"
        EAST = "EAST", "East"
        WEST = "WEST", "West"

    junction = models.ForeignKey(
        Junction,
        on_delete=models.CASCADE,
        related_name="vehicle_queues"
    )

    vehicle_id = models.CharField(max_length=100)

    vehicle_type = models.CharField(
        max_length=30,
        choices=VehicleType.choices
    )

    direction = models.CharField(
        max_length=10,
        choices=Direction.choices
    )

    priority = models.PositiveSmallIntegerField(default=1)

    last_sequence_no = models.PositiveIntegerField(default=0)

    arrival_time = models.DateTimeField()

    is_waiting = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["junction", "vehicle_id"],
                name="unique_vehicle_per_junction"
            )
        ]

        indexes = [
            models.Index(
                fields=["junction", "direction", "is_waiting"]
            ),
            models.Index(
                fields=["junction", "priority"]
            ),
        ]

    def __str__(self):
        return f"{self.vehicle_id} - {self.vehicle_type}"
