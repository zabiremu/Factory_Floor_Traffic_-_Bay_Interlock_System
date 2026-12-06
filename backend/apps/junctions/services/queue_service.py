from django.utils import timezone

from apps.telemetry.models import VehicleQueue, VehicleEvent

from .scheduling_engine import WaitingVehicle, SchedulingError


def get_waiting_vehicles(junction_id, now=None):

    if now is None:
        now = timezone.now()

    queue = VehicleQueue.objects.filter(
        junction_id=junction_id,
        is_waiting=True,
    ).order_by("vehicle_id")

    vehicles = []

    for item in queue:

        arrival = VehicleEvent.objects.filter(
            junction_id=junction_id,
            vehicle_id=item.vehicle_id,
            event_type="VEHICLE_ARRIVED",
            sequence_no=item.last_sequence_no,
        ).order_by(
            "received_at",
            "pk",
        ).first()

        if arrival is None:
            raise SchedulingError(
                f"Missing arrival event for {item.vehicle_id}"
            )

        waiting_seconds = max(
            0,
            int(
                (now - arrival.received_at).total_seconds()
            ),
        )

        vehicles.append(
            WaitingVehicle(
                vehicle_id=item.vehicle_id,
                vehicle_type=arrival.vehicle_type,
                direction=item.direction,
                waiting_seconds=waiting_seconds,
            )
        )

    return vehicles
