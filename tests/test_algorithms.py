"""Unit tests for baseline allocators and registry."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.algorithms import NearestElevatorAllocator, RoundRobinAllocator, create_allocator
from src.models import ElevatorState, Request, load_config

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "example.config.json"


class TestBaselineAlgorithms(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config(EXAMPLE_CONFIG_PATH)

    def test_nearest_picks_closest_eligible(self) -> None:
        alloc = NearestElevatorAllocator()
        alloc.initialize(self.config)

        # E2 is closer to floor 12 than E1, and serves 0->12.
        states = [
            ElevatorState("E1", 0.0, 0, []),
            ElevatorState("E2", 0.0, 10, []),
        ]
        resp = alloc.allocate(Request("R1", 0.0, 12, 0), states)
        self.assertEqual(resp.elevator_id, "E2")

        # E2 does not serve floor 7, so nearest must choose E1 even though E2 is closer.
        states_7 = [
            ElevatorState("E1", 0.0, 0, []),
            ElevatorState("E2", 0.0, 10, []),
        ]
        resp_7 = alloc.allocate(Request("R2", 0.0, 0, 7), states_7)
        self.assertEqual(resp_7.elevator_id, "E1")

    def test_round_robin_alternates_eligible(self) -> None:
        alloc = RoundRobinAllocator()
        alloc.initialize(self.config)
        states = [
            ElevatorState("E1", 0.0, 0, []),
            ElevatorState("E2", 0.0, 10, []),
        ]
        picks = [
            alloc.allocate(Request(f"R{i}", float(i), 0, 12), states).elevator_id
            for i in range(4)
        ]
        self.assertEqual(picks, ["E1", "E2", "E1", "E2"])

    def test_create_allocator_unknown_raises(self) -> None:
        with self.assertRaises(ValueError):
            create_allocator("bogus")


if __name__ == "__main__":
    unittest.main()
