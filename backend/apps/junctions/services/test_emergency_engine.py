from unittest import TestCase

from .scheduling_engine import (
    WaitingVehicle,
    SchedulingError,
)

from .emergency_engine import select_emergency_vehicle


class EmergencyEngineTests(TestCase):

    def vehicle(
        self,
        vehicle_id="EM-001",
        direction="NORTH",
        wait=10,
        vehicle_type="EMERGENCY",
    ):
        return WaitingVehicle(
            vehicle_id=vehicle_id,
            vehicle_type=vehicle_type,
            direction=direction,
            waiting_seconds=wait,
        )

    def test_empty_queue(self):
        self.assertIsNone(
            select_emergency_vehicle([])
        )

    def test_normal_vehicle_ignored(self):
        self.assertIsNone(
            select_emergency_vehicle([
                self.vehicle(vehicle_type="TRUCK")
            ])
        )

    def test_emergency_overrides_normal_vehicle(self):
        decision = select_emergency_vehicle([
            self.vehicle(
                vehicle_id="TRUCK-001",
                vehicle_type="TRUCK",
                wait=500,
            ),
            self.vehicle(
                vehicle_id="EM-001",
                direction="EAST",
                wait=1,
            ),
        ])

        self.assertEqual(
            decision.vehicle_id,
            "EM-001",
        )

        self.assertEqual(
            decision.selected_phase,
            "EW",
        )

    def test_longest_waiting_emergency_selected(self):
        decision = select_emergency_vehicle([
            self.vehicle(
                vehicle_id="EM-001",
                direction="NORTH",
                wait=10,
            ),
            self.vehicle(
                vehicle_id="EM-002",
                direction="EAST",
                wait=30,
            ),
        ])

        self.assertEqual(
            decision.vehicle_id,
            "EM-002",
        )

    def test_equal_wait_uses_vehicle_id(self):
        decision = select_emergency_vehicle([
            self.vehicle(vehicle_id="EM-002"),
            self.vehicle(vehicle_id="EM-001"),
        ])

        self.assertEqual(
            decision.vehicle_id,
            "EM-001",
        )

    def test_emergency_count(self):
        decision = select_emergency_vehicle([
            self.vehicle(vehicle_id="EM-001"),
            self.vehicle(vehicle_id="EM-002"),
            self.vehicle(
                vehicle_id="TRUCK-001",
                vehicle_type="TRUCK",
            ),
        ])

        self.assertEqual(
            decision.emergency_count,
            2,
        )

    def test_north_south_grouping(self):
        for direction in ("NORTH", "SOUTH"):

            decision = select_emergency_vehicle([
                self.vehicle(direction=direction)
            ])

            self.assertEqual(
                decision.selected_phase,
                "NS",
            )

    def test_east_west_grouping(self):
        for direction in ("EAST", "WEST"):

            decision = select_emergency_vehicle([
                self.vehicle(direction=direction)
            ])

            self.assertEqual(
                decision.selected_phase,
                "EW",
            )

    def test_invalid_direction_rejected(self):
        with self.assertRaises(SchedulingError):

            select_emergency_vehicle([
                self.vehicle(direction="INVALID")
            ])

    def test_deterministic_input_order(self):
        vehicles = [
            self.vehicle(vehicle_id="EM-001"),
            self.vehicle(vehicle_id="EM-002"),
        ]

        self.assertEqual(
            select_emergency_vehicle(vehicles),
            select_emergency_vehicle(
                list(reversed(vehicles))
            ),
        )

    def test_negative_wait_clamped(self):
        decision = select_emergency_vehicle([
            self.vehicle(wait=-10)
        ])

        self.assertEqual(
            decision.waiting_seconds,
            0,
        )
