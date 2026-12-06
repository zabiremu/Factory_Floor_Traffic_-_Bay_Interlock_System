from dataclasses import dataclass


QUEUE_WEIGHT = 10
WAIT_WEIGHT = 1
STARVATION_THRESHOLD = 60
STARVATION_BONUS = 100


VEHICLE_PRIORITY = {
    "EMERGENCY": 100,
    "TRUCK": 40,
    "FORKLIFT": 20,
    "EMPLOYEE": 10,
    "EMPLOYEE_VEHICLE": 10,
}


DIRECTION_GROUPS = {
    "NORTH": "NS",
    "SOUTH": "NS",
    "EAST": "EW",
    "WEST": "EW",
}


class SchedulingError(Exception):
    pass


@dataclass(frozen=True)
class WaitingVehicle:
    vehicle_id: str
    vehicle_type: str
    direction: str
    waiting_seconds: int


@dataclass(frozen=True)
class PhaseScore:
    phase: str
    queue_size: int
    priority_score: int
    longest_wait: int
    starvation_bonus: int
    total_score: int


@dataclass(frozen=True)
class SchedulingDecision:
    selected_phase: str | None
    ns_score: PhaseScore
    ew_score: PhaseScore
    reason: str


def calculate_phase_score(phase, vehicles):

    if phase not in {"NS", "EW"}:
        raise SchedulingError("Invalid phase.")

    selected = []

    for vehicle in vehicles:

        if vehicle.direction not in DIRECTION_GROUPS:
            raise SchedulingError("Invalid vehicle direction.")

        if vehicle.vehicle_type not in VEHICLE_PRIORITY:
            raise SchedulingError("Invalid vehicle type.")

        if DIRECTION_GROUPS[vehicle.direction] == phase:
            selected.append(vehicle)

    queue_size = len(selected)

    priority_score = sum(
        VEHICLE_PRIORITY[vehicle.vehicle_type]
        for vehicle in selected
    )

    longest_wait = max(
        (
            max(0, vehicle.waiting_seconds)
            for vehicle in selected
        ),
        default=0,
    )

    starvation_bonus = (
        STARVATION_BONUS
        if queue_size > 0
        and longest_wait >= STARVATION_THRESHOLD
        else 0
    )

    total_score = (
        queue_size * QUEUE_WEIGHT
        + priority_score
        + longest_wait * WAIT_WEIGHT
        + starvation_bonus
    )

    return PhaseScore(
        phase=phase,
        queue_size=queue_size,
        priority_score=priority_score,
        longest_wait=longest_wait,
        starvation_bonus=starvation_bonus,
        total_score=total_score,
    )


def make_scheduling_decision(
    vehicles,
    current_phase=None,
):

    vehicles = tuple(vehicles)

    if current_phase not in {None, "NS", "EW"}:
        raise SchedulingError("Invalid current phase.")

    ns = calculate_phase_score("NS", vehicles)
    ew = calculate_phase_score("EW", vehicles)

    if ns.queue_size == 0 and ew.queue_size == 0:
        return SchedulingDecision(
            selected_phase=None,
            ns_score=ns,
            ew_score=ew,
            reason="NO_WAITING_VEHICLES",
        )

    # Starvation takes precedence over normal scoring.
    starved = [
        phase
        for phase in (ns, ew)
        if phase.queue_size > 0
        and phase.longest_wait >= STARVATION_THRESHOLD
    ]

    if starved:
        winner = max(
            starved,
            key=lambda phase: (
                phase.longest_wait,
                phase.total_score,
                phase.phase == "NS",
            ),
        )

        reason = "STARVATION_PROTECTION"

    elif ns.total_score > ew.total_score:
        winner = ns
        reason = "HIGHER_SCORE"

    elif ew.total_score > ns.total_score:
        winner = ew
        reason = "HIGHER_SCORE"

    elif ns.longest_wait > ew.longest_wait:
        winner = ns
        reason = "LONGER_WAIT"

    elif ew.longest_wait > ns.longest_wait:
        winner = ew
        reason = "LONGER_WAIT"

    elif current_phase == "NS":
        winner = ns
        reason = "KEEP_CURRENT_PHASE"

    elif current_phase == "EW":
        winner = ew
        reason = "KEEP_CURRENT_PHASE"

    else:
        winner = ns
        reason = "DETERMINISTIC_TIE_BREAK"

    return SchedulingDecision(
        selected_phase=winner.phase,
        ns_score=ns,
        ew_score=ew,
        reason=reason,
    )
