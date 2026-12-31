"""Unit and benchmark tests for SmartCostAllocator and smart_core (TC-08)."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.algorithms import (
    NearestElevatorAllocator,
    RoundRobinAllocator,
    SmartCostAllocator,
    smart_core,
)
from src.benchmark import run_benchmark
from src.generator import generate_requests
from src.models import ElevatorState, Request, load_config
from src.simulator import Simulator, travel_time_s

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "example.config.json"
TOWER_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "tower.config.json"


class TestSmartCore(unittest.TestCase):
    def test_travel_time_matches_physics(self) -> None:
        for d in (0, 1, 2.133, 7, 20):
            with self.subTest(d=d):
                self.assertAlmostEqual(
                    smart_core.travel_time(d, 0.8, 0.3),
                    travel_time_s(d, 0.8, 0.3),
                    places=9,
                )

    def test_simulate_route_contract_sanity(self) -> None:
        """Reproduces CONTRACT.md §12 completion time (22.2167s)."""
        p = {
            "v": 0.8,
            "a": 0.3,
            "door_open": 2.0,
            "door_close": 2.5,
            "board": 1.2,
            "max_persons": 13,
        }
        comps, overflow = smart_core.simulate_route(0, 0, 3.10, [("R1", 0, 7)], [], p)
        self.assertAlmostEqual(comps["R1"], 22.2167, places=3)
        self.assertEqual(overflow, {})

    def test_look_next_ordering(self) -> None:
        self.assertEqual(smart_core.look_next(5, 1, [8, 2]), 8)
        self.assertEqual(smart_core.look_next(5, -1, [8, 2]), 2)
        self.assertEqual(smart_core.look_next(5, 0, [3, 7]), 7)  # tie goes up
        self.assertEqual(smart_core.look_next(5, 0, [4, 7]), 4)


class TestSmartAllocator(unittest.TestCase):
    def setUp(self) -> None:
        self.example_cfg = load_config(EXAMPLE_CONFIG_PATH)
        self.tower_cfg = load_config(TOWER_CONFIG_PATH)

    def test_internal_model_sync(self) -> None:
        alloc = SmartCostAllocator()
        alloc.initialize(self.example_cfg)
        states = [ElevatorState("E1", 0.0, 0, []), ElevatorState("E2", 0.0, 10, [])]
        resp = alloc.allocate(Request("R1", 0.0, 0, 12), states)
        chosen = resp.elevator_id
        self.assertEqual(alloc._assigned[chosen][0][3], "waiting")

        # src (0) left queue, dst (12) still in queue -> promoted to riding
        alloc._sync([ElevatorState(chosen, 5.0, 2, [12])])
        self.assertEqual(alloc._assigned[chosen][0][3], "riding")

        # dst (12) left queue -> removed
        alloc._sync([ElevatorState(chosen, 20.0, 12, [])])
        self.assertEqual(alloc._assigned[chosen], [])

    def test_sync_drops_rejected_passenger_when_persons_zero(self) -> None:
        alloc = SmartCostAllocator()
        alloc.initialize(self.example_cfg)
        alloc._assigned["E1"] = [["R1", 0, 12, "waiting"]]
        # src (0) left queue, dst (12) is still in queue for someone else, but persons == 0
        alloc._sync([ElevatorState("E1", 5.0, 2, [12], persons=0)])
        self.assertEqual(alloc._assigned["E1"], [])

    def test_marginal_cost_penalizes_induced_overflow(self) -> None:
        p = {
            "v": 1.0,
            "a": 0.5,
            "door_open": 1.0,
            "door_close": 1.0,
            "board": 1.0,
            "max_persons": 1,
        }
        # Existing passenger waits at floor 5 -> 10; new passenger boards earlier at 0 -> 10
        # causing the existing passenger at floor 5 to overflow capacity.
        cost_with_penalty = smart_core.marginal_cost(
            0, 1, 0.0, [("W1", 5, 10)], [], ("N1", 0, 10), p, overflow_penalty=120.0
        )
        cost_no_penalty = smart_core.marginal_cost(
            0, 1, 0.0, [("W1", 5, 10)], [], ("N1", 0, 10), p, overflow_penalty=0.0
        )
        self.assertAlmostEqual(cost_with_penalty - cost_no_penalty, 120.0, places=6)

    def test_marginal_cost_invariant_to_absolute_time(self) -> None:
        """Item 10: marginal_cost uses relative time so float32 on ESP32 stays accurate."""
        p = {
            "v": 0.8,
            "a": 0.3,
            "door_open": 2.0,
            "door_close": 2.5,
            "board": 1.2,
            "max_persons": 13,
        }
        c0 = smart_core.marginal_cost(0, 1, 0.0, [("W1", 2, 8)], [("R0", 5)], ("N1", 3, 10), p)
        c_late = smart_core.marginal_cost(0, 1, 50000.0, [("W1", 2, 8)], [("R0", 5)], ("N1", 3, 10), p)
        self.assertEqual(c0, c_late)

    def test_weight_sensor_triggers_overflow_penalty(self) -> None:
        """Weight sensor (load_kg) near max_weight_kg incurs overflow_penalty even if persons < max."""
        p = {
            "v": 1.0,
            "a": 0.5,
            "door_open": 1.0,
            "door_close": 1.0,
            "board": 1.0,
            "max_persons": 10,
            "max_weight_kg": 400.0,
        }
        c_light = smart_core.marginal_cost(
            0, 0, 0.0, [], [], ("N1", 0, 5), p, overflow_penalty=120.0, initial_load_kg=100.0
        )
        c_heavy = smart_core.marginal_cost(
            0, 0, 0.0, [], [], ("N1", 0, 5), p, overflow_penalty=120.0, initial_load_kg=360.0
        )
        self.assertAlmostEqual(c_heavy - c_light, 120.0, places=6)

    def test_prefers_idle_express_over_busy_local(self) -> None:
        alloc = SmartCostAllocator()
        alloc.initialize(self.example_cfg)
        alloc._assigned["E1"] = [[f"X{f}", 0, f, "riding"] for f in range(2, 10)]
        states = [
            ElevatorState("E1", 10.0, 0, [2, 3, 4, 5, 6, 7, 8, 9], persons=8),
            ElevatorState("E2", 10.0, 10, [], persons=0),
        ]
        resp = alloc.allocate(Request("R1", 10.0, 12, 20), states)
        self.assertEqual(resp.elevator_id, "E2")

    def test_smart_beats_baselines_tc08(self) -> None:
        """TC-08: Smart outperforms both nearest and round_robin across patterns."""
        rows = run_benchmark(
            self.tower_cfg,
            num=300,
            duration=1800.0,
            seeds=[1, 2],
            patterns=["up_peak", "mixed"],
            algos=["nearest", "round_robin", "smart"],
        )
        for pattern in ("up_peak", "mixed"):
            means = {}
            for algo in ("nearest", "round_robin", "smart"):
                vals = [r["avg_total_s"] for r in rows if r["pattern"] == pattern and r["algorithm"] == algo]
                means[algo] = sum(vals) / len(vals)
            self.assertLess(means["smart"], means["nearest"], f"{pattern}: {means}")
            self.assertLess(means["smart"], means["round_robin"], f"{pattern}: {means}")

        reqs = generate_requests(self.example_cfg, 100, 600.0)
        ex_nearest = Simulator(self.example_cfg, NearestElevatorAllocator()).run(reqs).metrics["avg_total_s"]
        ex_rr = Simulator(self.example_cfg, RoundRobinAllocator()).run(reqs).metrics["avg_total_s"]
        ex_smart = Simulator(self.example_cfg, SmartCostAllocator()).run(reqs).metrics["avg_total_s"]
        self.assertLess(ex_smart, ex_nearest)
        self.assertLess(ex_smart, ex_rr)

    def test_determinism_and_completion(self) -> None:
        reqs = generate_requests(self.tower_cfg, 300, 1800.0)
        r1 = Simulator(self.tower_cfg, SmartCostAllocator()).run(reqs)
        r2 = Simulator(self.tower_cfg, SmartCostAllocator()).run(reqs)
        self.assertEqual(r1.metrics["num_completed"], 300.0)
        self.assertEqual(r1.events, r2.events)


if __name__ == "__main__":
    unittest.main()
