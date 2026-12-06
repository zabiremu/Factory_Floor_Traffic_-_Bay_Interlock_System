from unittest import TestCase

from .scheduling_engine import (
    WaitingVehicle,
    SchedulingError,
    calculate_phase_score,
    make_scheduling_decision,
)


class SchedulingEngineTests(TestCase):

    def vehicle(
        self,
        vehicle_id="V001",
        vehicle_type="TRUCK",
        direction="NORTH",
        wait=0,
    ):
        return WaitingVehicle(
            vehicle_id=vehicle_id,
            vehicle_type=vehicle_type,
            direction=direction,
            waiting_seconds=wait,
        )

    def test_empty_queue(self):
        decision = make_scheduling_decision([])

        self.assertIsNone(decision.selected_phase)
        self.assertEqual(decision.ns_score.total_score, 0)
        self.assertEqual(decision.ew_score.total_score, 0)

    def test_queue_size_contribution(self):
        vehicles = [
            self.vehicle(vehicle_id="V001"),
            self.vehicle(vehicle_id="V002"),
        ]

        score = calculate_phase_score("NS", vehicles)

        self.assertEqual(score.queue_size, 2)
        self.assertEqual(score.total_score, 100)

    def test_truck_priority(self):
        score = calculate_phase_score(
            "NS",
            [self.vehicle(vehicle_type="TRUCK")],
        )

        self.assertEqual(score.priority_score, 40)

    def test_emergency_priority(self):
        score = calculate_phase_score(
            "NS",
            [self.vehicle(vehicle_type="EMERGENCY")],
        )

        self.assertEqual(score.priority_score, 100)

    def test_employee_vehicle_type_supported(self):
        score = calculate_phase_score(
            "NS",
            [self.vehicle(vehicle_type="EMPLOYEE_VEHICLE")],
        )

        self.assertEqual(score.priority_score, 10)

    def test_longest_wait_contribution(self):
        vehicles = [
            self.vehicle(vehicle_id="V001", wait=10),
            self.vehicle(vehicle_id="V002", wait=25),
        ]

        score = calculate_phase_score("NS", vehicles)

        self.assertEqual(score.longest_wait, 25)
        self.assertEqual(score.total_score, 125)

    def test_starvation_bonus(self):
        score = calculate_phase_score(
            "NS",
            [self.vehicle(wait=60)],
        )

        self.assertEqual(score.starvation_bonus, 100)
        self.assertEqual(score.total_score, 210)

    def test_starvation_threshold_not_reached(self):
        score = calculate_phase_score(
            "NS",
            [self.vehicle(wait=59)],
        )

        self.assertEqual(score.starvation_bonus, 0)

    def test_negative_wait_is_clamped(self):
        score = calculate_phase_score(
            "NS",
            [self.vehicle(wait=-10)],
        )

        self.assertEqual(score.longest_wait, 0)

    def test_north_south_grouping(self):
        vehicles = [
            self.vehicle(vehicle_id="V001", direction="NORTH"),
            self.vehicle(vehicle_id="V002", direction="SOUTH"),
            self.vehicle(vehicle_id="V003", direction="EAST"),
        ]

        score = calculate_phase_score("NS", vehicles)

        self.assertEqual(score.queue_size, 2)

    def test_east_west_grouping(self):
        vehicles = [
            self.vehicle(vehicle_id="V001", direction="EAST"),
            self.vehicle(vehicle_id="V002", direction="WEST"),
            self.vehicle(vehicle_id="V003", direction="NORTH"),
        ]

        score = calculate_phase_score("EW", vehicles)

        self.assertEqual(score.queue_size, 2)

    def test_higher_score_selected(self):
        vehicles = [
            self.vehicle(
                vehicle_id="V001",
                vehicle_type="EMPLOYEE_VEHICLE",
                direction="NORTH",
            ),
            self.vehicle(
                vehicle_id="V002",
                vehicle_type="TRUCK",
                direction="EAST",
            ),
        ]

        decision = make_scheduling_decision(vehicles)

        self.assertEqual(decision.selected_phase, "EW")
        self.assertEqual(decision.reason, "HIGHER_SCORE")

    def test_starved_phase_overrides_large_queue(self):
        vehicles = [
            self.vehicle(
                vehicle_id=f"TRUCK-{index}",
                direction="NORTH",
            )
            for index in range(20)
        ]

        vehicles.append(
            self.vehicle(
                vehicle_id="EMPLOYEE-001",
                vehicle_type="EMPLOYEE_VEHICLE",
                direction="EAST",
                wait=65,
            )
        )

        decision = make_scheduling_decision(vehicles)

        self.assertEqual(decision.selected_phase, "EW")
        self.assertEqual(
            decision.reason,
            "STARVATION_PROTECTION",
        )

    def test_longest_starved_phase_selected(self):
        vehicles = [
            self.vehicle(
                vehicle_id="V001",
                direction="NORTH",
                wait=70,
            ),
            self.vehicle(
                vehicle_id="V002",
                direction="EAST",
                wait=90,
            ),
        ]

        decision = make_scheduling_decision(vehicles)

        self.assertEqual(decision.selected_phase, "EW")

    def test_equal_scores_keep_current_phase(self):
        vehicles = [
            self.vehicle(vehicle_id="V001", direction="NORTH"),
            self.vehicle(vehicle_id="V002", direction="EAST"),
        ]

        decision = make_scheduling_decision(
            vehicles,
            current_phase="EW",
        )

        self.assertEqual(decision.selected_phase, "EW")
        self.assertEqual(decision.reason, "KEEP_CURRENT_PHASE")

    def test_default_tie_break_is_north_south(self):
        vehicles = [
            self.vehicle(vehicle_id="V001", direction="NORTH"),
            self.vehicle(vehicle_id="V002", direction="EAST"),
        ]

        decision = make_scheduling_decision(vehicles)

        self.assertEqual(decision.selected_phase, "NS")

    def test_invalid_direction_rejected(self):
        with self.assertRaises(SchedulingError):
            make_scheduling_decision(
                [self.vehicle(direction="INVALID")]
            )

    def test_invalid_vehicle_type_rejected(self):
        with self.assertRaises(SchedulingError):
            make_scheduling_decision(
                [self.vehicle(vehicle_type="INVALID")]
            )

    def test_invalid_current_phase_rejected(self):
        with self.assertRaises(SchedulingError):
            make_scheduling_decision(
                [],
                current_phase="INVALID",
            )

    def test_deterministic_result(self):
        vehicles = [
            self.vehicle(vehicle_id="V001", direction="NORTH"),
            self.vehicle(vehicle_id="V002", direction="EAST"),
        ]

        first = make_scheduling_decision(vehicles)

        for _ in range(10):
            self.assertEqual(
                first,
                make_scheduling_decision(vehicles),
            )

    def test_input_order_does_not_change_decision(self):
        vehicles = [
            self.vehicle(vehicle_id="V001", direction="NORTH"),
            self.vehicle(vehicle_id="V002", direction="EAST"),
            self.vehicle(vehicle_id="V003", direction="WEST"),
        ]

        self.assertEqual(
            make_scheduling_decision(vehicles),
            make_scheduling_decision(list(reversed(vehicles))),
        )
