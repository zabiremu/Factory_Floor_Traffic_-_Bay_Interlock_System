
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from apps.telemetry.serializers import VehicleEventSerializer
from apps.telemetry.services import process_telemetry_event


@api_view(["POST"])
def create_telemetry_event(request):

    serializer = VehicleEventSerializer(data=request.data)

    # Validate incoming request.
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "message": "Invalid telemetry event.",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Process the event through the domain service.
    result = process_telemetry_event(
        serializer.validated_data
    )

    event = result["event"]
    queue = result["queue"]

    response_data = {
        "success": True,
        "message": result["reason"],
        "duplicate": result["duplicate"],
        "processed": result["processed"],
        "event": {
            "id": event.id,
            "event_id": str(event.event_id),
            "junction": event.junction_id,
            "vehicle_id": event.vehicle_id,
            "vehicle_type": event.vehicle_type,
            "event_type": event.event_type,
            "direction": event.direction,
            "sequence_no": event.sequence_no,
        },
        "queue": None,
    }

    if queue is not None:
        response_data["queue"] = {
            "vehicle_id": queue.vehicle_id,
            "vehicle_type": queue.vehicle_type,
            "direction": queue.direction,
            "priority": queue.priority,
            "last_sequence_no": queue.last_sequence_no,
            "is_waiting": queue.is_waiting,
        }

    if result["duplicate"]:
        response_status = status.HTTP_200_OK

    elif not result["processed"]:
        response_status = status.HTTP_202_ACCEPTED

    else:
        response_status = status.HTTP_201_CREATED

    return Response(
        response_data,
        status=response_status,
    )
