
from django.db import transaction

from apps.junctions.models import Junction
from apps.telemetry.models import VehicleEvent, VehicleQueue


VEHICLE_PRIORITY = {
    "EMERGENCY": 4,
    "TRUCK": 3,
    "FORKLIFT": 2,
    "EMPLOYEE_VEHICLE": 1,
}

EVENT_TYPE_MAPPING = {
    "ARRIVED": VehicleEvent.EventType.VEHICLE_ARRIVED,
    "CLEARED": VehicleEvent.EventType.VEHICLE_CLEARED,
}


@transaction.atomic
def process_telemetry_event(validated_data):
    """
    Save a telemetry event and safely update its vehicle queue.

    Returns:
        dict: Event processing result.
    """

    event_id = validated_data["event_id"]
    junction = validated_data["junction"]

    # Lock the Junction row to serialize events for this junction.
    locked_junction = Junction.objects.select_for_update().get(
        pk=junction.pk
    )

    # Idempotency: do not process the same event twice.
    existing_event = VehicleEvent.objects.filter(
        event_id=event_id
    ).first()

    if existing_event:
        return {
            "event": existing_event,
            "duplicate": True,
            "processed": False,
            "reason": "Duplicate event.",
            "queue": None,
        }

    event_type = validated_data["event_type"]

    # Save the original event.
    event = VehicleEvent.objects.create(
        **{
            **validated_data,
            "junction": locked_junction,
            "event_type": EVENT_TYPE_MAPPING[event_type],
        }
    )

    vehicle_id = validated_data["vehicle_id"]
    vehicle_type = validated_data["vehicle_type"]
    direction = validated_data["direction"]
    sequence_no = validated_data["sequence_no"]
    timestamp = validated_data["timestamp"]

    priority = VEHICLE_PRIORITY[vehicle_type]

    # Lock the vehicle queue row if it already exists.
    queue = VehicleQueue.objects.select_for_update().filter(
        junction=locked_junction,
        vehicle_id=vehicle_id,
    ).first()

    # First event received for this vehicle.
    if queue is None:
        queue = VehicleQueue.objects.create(
            junction=locked_junction,
            vehicle_id=vehicle_id,
            vehicle_type=vehicle_type,
            direction=direction,
            priority=priority,
            last_sequence_no=sequence_no,
            arrival_time=timestamp,
            is_waiting=(event_type == "ARRIVED"),
        )

        return {
            "event": event,
            "duplicate": False,
            "processed": True,
            "reason": "First event recorded.",
            "queue": queue,
        }

    # Ignore stale or out-of-order sequence numbers.
    if sequence_no <= queue.last_sequence_no:
        return {
            "event": event,
            "duplicate": False,
            "processed": False,
            "reason": "Stale sequence number. Queue was not changed.",
            "queue": queue,
        }

    # Update the queue using the newer event.
    queue.vehicle_type = vehicle_type
    queue.direction = direction
    queue.priority = priority
    queue.last_sequence_no = sequence_no

    if event_type == "ARRIVED":
        queue.arrival_time = timestamp
        queue.is_waiting = True

    elif event_type == "CLEARED":
        queue.is_waiting = False

    queue.save(
        update_fields=[
            "vehicle_type",
            "direction",
            "priority",
            "last_sequence_no",
            "arrival_time",
            "is_waiting",
            "updated_at",
        ]
    )

    return {
        "event": event,
        "duplicate": False,
        "processed": True,
        "reason": "Event processed successfully.",
        "queue": queue,
    }
