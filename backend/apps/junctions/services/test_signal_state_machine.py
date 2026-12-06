from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase

from .safety_validator import validate_signal_configuration, SignalSafetyError

from .signal_state_machine import (
    NORTH_SOUTH,
    EAST_WEST,
    ALL_RED,
    SignalStateMachineError,
    start_transition,
    advance_transition,
    acknowledge_transition,
)


class SignalStateMachineTests(TestCase):

    def setUp(self):
        self.now = datetime.now(timezone.utc)

        self.state = SimpleNamespace(
            mode="AUTOMATIC",
            desired_signals=NORTH_SOUTH.copy(),
            actual_signals=NORTH_SOUTH.copy(),
            transition_phase="IDLE",
            transition_target=None,
            transition_started_at=None,
            transition_deadline=None,
            version=0,
        )

    def apply(self, changes):
        for key, value in changes.items():
            setattr(self.state, key, value)

    def start(self):
        changes = start_transition(
            self.state,
            target=EAST_WEST,
        )

        self.apply(changes)

    def ack(self, now=None):
        changes = acknowledge_transition(
            self.state,
            self.state.desired_signals.copy(),
            now or self.now,
        )

        self.apply(changes)

    def advance(self, now):
        changes = advance_transition(
            self.state,
            now=now,
        )

        self.apply(changes)

    def test_valid_signal_configuration(self):
        validate_signal_configuration(NORTH_SOUTH)
        validate_signal_configuration(EAST_WEST)
        validate_signal_configuration(ALL_RED)

    def test_conflicting_green_rejected(self):
        invalid = {
            key: "GREEN"
            for key in ALL_RED
        }

        with self.assertRaises(SignalSafetyError):
            validate_signal_configuration(invalid)

    def test_transition_starts_with_yellow(self):
        self.start()

        self.assertEqual(
            self.state.transition_phase,
            "YELLOW",
        )

        self.assertIn(
            "YELLOW",
            self.state.desired_signals.values(),
        )

        self.assertNotIn(
            "GREEN",
            self.state.desired_signals.values(),
        )

        self.assertEqual(
            self.state.actual_signals,
            NORTH_SOUTH,
        )

    def test_target_is_preserved(self):
        self.start()

        self.assertEqual(
            self.state.transition_target,
            EAST_WEST,
        )

    def test_no_ack_no_advance(self):
        self.start()

        with self.assertRaises(SignalStateMachineError):
            self.advance(
                self.now + timedelta(seconds=10)
            )

    def test_overlapping_transition_rejected(self):
        self.start()

        with self.assertRaises(SignalStateMachineError):
            start_transition(
                self.state,
                target=EAST_WEST,
            )

    def test_full_safe_transition(self):
        self.start()
        self.ack()

        self.assertEqual(
            self.state.transition_deadline,
            self.now + timedelta(seconds=5),
        )

        self.advance(
            self.now + timedelta(seconds=5)
        )

        self.assertEqual(
            self.state.transition_phase,
            "ALL_RED",
        )

        self.assertEqual(
            self.state.desired_signals,
            ALL_RED,
        )

        red_ack_time = self.now + timedelta(seconds=5)

        self.ack(red_ack_time)

        self.assertEqual(
            self.state.transition_deadline,
            red_ack_time + timedelta(seconds=2),
        )

        self.advance(
            self.now + timedelta(seconds=7)
        )

        self.assertEqual(
            self.state.transition_phase,
            "GREEN_PENDING",
        )

        self.assertEqual(
            self.state.actual_signals,
            ALL_RED,
        )

        self.ack(
            self.now + timedelta(seconds=7)
        )

        self.assertEqual(
            self.state.transition_phase,
            "IDLE",
        )

        self.assertEqual(
            self.state.actual_signals,
            EAST_WEST,
        )

        self.assertIsNone(
            self.state.transition_target
        )

    def test_duplicate_ack_rejected(self):
        self.start()
        self.ack()

        with self.assertRaises(SignalStateMachineError):
            self.ack()

    def test_degraded_mode_blocks_transition(self):
        self.state.mode = "DEGRADED"

        with self.assertRaises(SignalStateMachineError):
            self.start()

    def test_fail_safe_mode_blocks_transition(self):
        self.state.mode = "FAIL_SAFE"

        with self.assertRaises(SignalStateMachineError):
            self.start()

    def test_initial_all_red_requires_clearance(self):
        self.state.desired_signals = ALL_RED.copy()
        self.state.actual_signals = ALL_RED.copy()

        self.start()

        self.assertEqual(
            self.state.transition_phase,
            "ALL_RED",
        )

        self.ack()

        self.assertEqual(
            self.state.transition_deadline,
            self.now + timedelta(seconds=2),
        )

