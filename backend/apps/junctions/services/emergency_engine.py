from dataclasses import dataclass

from .scheduling_engine import DIRECTION_GROUPS, SchedulingError


@dataclass(frozen=True)
class EmergencyDecision:
    vehicle_id: str
    direction: str
    selected_phase: str
    waiting_seconds: int
    emergency_count: int


def select_emergency_vehicle(vehicles):

    emergencies = [
        vehicle
        for vehicle in vehicles
        if vehicle.vehicle_type == "EMERGENCY"
    ]

    if not emergencies:
        return None

    for vehicle in emergencies:

        if vehicle.direction not in DIRECTION_GROUPS:
            raise SchedulingError(
                "Invalid emergency vehicle direction."
            )

    selected = min(
        emergencies,
        key=lambda vehicle: (
            -max(0, vehicle.waiting_seconds),
            vehicle.vehicle_id,
            vehicle.direction,
        ),
    )

    return EmergencyDecision(
        vehicle_id=selected.vehicle_id,
        direction=selected.direction,
        selected_phase=DIRECTION_GROUPS[
            selected.direction
        ],
        waiting_seconds=max(
            0,
            selected.waiting_seconds,
        ),
        emergency_count=len(emergencies),
    )
