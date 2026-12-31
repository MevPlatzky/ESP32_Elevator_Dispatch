"""Unit and system tests for the discrete-event elevator simulator (TC-06, TC-07, NFR-01, NFR-02)."""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from collections import defaultdict
from pathlib import Path

from src.algorithms import Allocator, NearestElevatorAllocator
from src.generator import generate_requests
from src.models import (
    ContractValidationError,
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
    load_config,
    read_output_csv,
    validate_config,
    validate_elevator_state,
    write_output_csv,
)
from src.simulator import ElevatorPhase, Passenger, SimulatedElevator, Simulator, metrics_from_events

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "example.config.json"


def _load_example_raw() -> dict:
    with EXAMPLE_CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def _single_elevator_config(max_persons: int = 10, max_weight_kg: float = 1000.0) -> SimulationConfig:
    return validate_config(
        {
            "seed": 42,
            "building": {
                "name": "Test Building",
                "floors": {"min": 0, "max": 10},
                "elevators": [
                    {
                        "id": "E1",
                        "floors": {"min": 0, "max": 10},
                        "initial_floor": 0,
                        "max_weight_kg": max_weight_kg,
                        "max_persons": max_persons,
                        "door_open_s": 2.0,
                        "door_close_s": 2.5,
                        "max_speed_floors_per_s": 0.8,
                        "acceleration_floors_per_s2": 0.3,
                        "boarding_time_s": {"mean": 1.2, "std": 0.0, "min": 0.3},
                    }
                ],
            },
        }
    )


class _SpyAllocator(Allocator):
    name = "spy"

    def __init__(self, inner: Allocator, config: SimulationConfig) -> None:
        super().__init__()
        self._inner = inner
        self._expected_config = config
        self.calls: list[tuple[float, list[float]]] = []

    def initialize(self, config: SimulationConfig) -> None:
        super().initialize(config)
        self._inner.initialize(config)

    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        for st in states:
            validate_elevator_state(st, self._expected_config)
        self.calls.append((request.time_s, [st.time_s for st in states]))
        return self._inner.allocate(request, states)


class _BadAllocator(Allocator):
    name = "bad"

    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        return Response(request_id=request.request_id, elevator_id="E2")


class TestSimulator(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config(EXAMPLE_CONFIG_PATH)

    def test_contract_example_tc07(self) -> None:
        """TC-07: Single request R1 at 3.10 (0->7) reproduces CONTRACT.md §12 timings."""
        raw = _load_example_raw()
        raw["building"]["elevators"][0]["boarding_time_s"]["std"] = 0.0
        cfg = validate_config(raw)

        sim = Simulator(cfg, NearestElevatorAllocator())
        result = sim.run([Request("R1", 3.10, 0, 7)])
        self.assertEqual(len(result.events), 3)

        assign, pickup, dropoff = result.events
        self.assertEqual(assign.event, "ASSIGN")
        self.assertEqual(assign.elevator_id, "E1")
        self.assertAlmostEqual(assign.time_s, 3.10, places=2)
        self.assertEqual(assign.floor, 0)

        self.assertEqual(pickup.event, "PICKUP")
        self.assertAlmostEqual(pickup.time_s, 5.10, places=2)
        self.assertEqual(pickup.floor, 0)

        self.assertEqual(dropoff.event, "DROPOFF")
        self.assertAlmostEqual(dropoff.time_s, 22.22, places=2)
        self.assertEqual(dropoff.floor, 7)

    def test_full_by_persons_rerequest_tc06(self) -> None:
        """TC-06: With max_persons=1, second simultaneous passenger re-requests as R2-r1."""
        cfg = _single_elevator_config(max_persons=1)
        sim = Simulator(cfg, NearestElevatorAllocator())
        result = sim.run([Request("R1", 1.0, 0, 5), Request("R2", 1.0, 0, 5)])

        self.assertEqual(result.metrics["num_completed"], 2.0)
        self.assertEqual(result.metrics["num_rerequests"], 1.0)

        by_id: dict[str, list[str]] = defaultdict(list)
        for ev in result.events:
            by_id[ev.request_id].append(ev.event)

        self.assertEqual(by_id["R1"], ["ASSIGN", "PICKUP", "DROPOFF"])
        self.assertEqual(by_id["R2"], ["ASSIGN"])
        self.assertEqual(by_id["R2-r1"], ["ASSIGN", "PICKUP", "DROPOFF"])

        # Item 6: metrics_from_events merges R2 and R2-r1 so CSV metrics match simulator metrics.
        ev_metrics = metrics_from_events(result.events)
        self.assertEqual(ev_metrics["num_completed_requests"], 2.0)
        self.assertEqual(ev_metrics["num_rerequests"], 1.0)
        self.assertAlmostEqual(ev_metrics["avg_wait_s"], result.metrics["avg_wait_s"], places=3)
        self.assertAlmostEqual(ev_metrics["avg_travel_s"], result.metrics["avg_travel_s"], places=3)
        self.assertAlmostEqual(ev_metrics["avg_total_s"], result.metrics["avg_total_s"], places=3)

    def test_simulator_lifecycle_controls_tc11(self) -> None:
        """TC-11 / REQ-11: step(), get_states(), stop(), and reset() behave cleanly."""
        sim = Simulator(self.config, NearestElevatorAllocator())
        sim.load([Request("R1", 1.0, 0, 5), Request("R2", 5.0, 0, 7)])
        self.assertTrue(sim.step())
        self.assertAlmostEqual(sim.clock, 1.0)
        states = sim.get_states()
        self.assertEqual(len(states), 2)

        sim.stop()
        sim.reset()
        self.assertEqual(sim.clock, 0.0)
        self.assertEqual(sim.passengers, [])

    def test_full_by_weight_rerequest(self) -> None:
        """With max_persons=10 and max_weight_kg=100, two ~75kg passengers trigger a re-request."""
        cfg = _single_elevator_config(max_persons=10, max_weight_kg=100.0)
        sim = Simulator(cfg, NearestElevatorAllocator())
        result = sim.run([Request("R1", 1.0, 0, 5), Request("R2", 1.0, 0, 5)])

        self.assertEqual(result.metrics["num_completed"], 2.0)
        self.assertGreaterEqual(result.metrics["num_rerequests"], 1.0)

    def test_system_run_and_output_csv(self) -> None:
        """Full 100-request simulation produces valid events and CSV round-trip."""
        requests = generate_requests(self.config, 100, 600.0)
        sim = Simulator(self.config, NearestElevatorAllocator())
        result = sim.run(requests)

        self.assertEqual(result.metrics["num_completed"], 100.0)
        by_id: dict[str, dict[str, tuple[float, int]]] = defaultdict(dict)
        for ev in result.events:
            self.assertNotIn(ev.event, by_id[ev.request_id])
            by_id[ev.request_id][ev.event] = (ev.time_s, ev.floor)

        completed_ids = [rid for rid, evs in by_id.items() if len(evs) == 3]
        self.assertEqual(len(completed_ids), 100)
        for p in result.passengers:
            evs = by_id[p.request_id]
            t_assign, _ = evs["ASSIGN"]
            t_pickup, f_pickup = evs["PICKUP"]
            t_drop, f_drop = evs["DROPOFF"]
            self.assertLessEqual(t_assign, t_pickup)
            self.assertLessEqual(t_pickup, t_drop)
            self.assertEqual(f_pickup, p.src)
            self.assertEqual(f_drop, p.dst)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "output.csv"
            write_output_csv(result.events, path)
            loaded = read_output_csv(path)
            self.assertEqual(len(loaded), len(result.events))

    def test_determinism_nfr01(self) -> None:
        """NFR-01: Two identical runs produce identical events."""
        requests = generate_requests(self.config, 60, 400.0)
        r1 = Simulator(self.config, NearestElevatorAllocator()).run(requests)
        r2 = Simulator(self.config, NearestElevatorAllocator()).run(requests)
        self.assertEqual(r1.events, r2.events)
        self.assertEqual(r1.metrics, r2.metrics)

    def test_states_valid_and_online(self) -> None:
        """All ElevatorState snapshots passed to allocator are valid and strictly online."""
        requests = generate_requests(self.config, 50, 300.0)
        spy = _SpyAllocator(NearestElevatorAllocator(), self.config)
        Simulator(self.config, spy).run(requests)

        self.assertGreaterEqual(len(spy.calls), 50)
        prev_t = -1.0
        for req_t, state_times in spy.calls:
            self.assertGreaterEqual(req_t, prev_t)
            for st_t in state_times:
                self.assertEqual(st_t, req_t)
            prev_t = req_t

    def test_invalid_allocator_response_rejected(self) -> None:
        """Returning E2 for 0->7 raises ContractValidationError (Rule 8)."""
        sim = Simulator(self.config, _BadAllocator())
        with self.assertRaises(ContractValidationError):
            sim.run([Request("R1", 1.0, 0, 7)])

    def test_performance_nfr02(self) -> None:
        """NFR-02: 1000 requests on 20 floors / 4 elevators completes in under 2.0 seconds."""
        raw_elev = _load_example_raw()["building"]["elevators"][0]
        elevators = []
        for idx in range(1, 5):
            e = dict(raw_elev)
            e["id"] = f"E{idx}"
            e["floors"] = {"min": 0, "max": 20}
            e["initial_floor"] = 0
            elevators.append(e)

        cfg = validate_config(
            {
                "seed": 42,
                "building": {
                    "name": "Perf Tower",
                    "floors": {"min": 0, "max": 20},
                    "elevators": elevators,
                },
            }
        )
        requests = generate_requests(cfg, 1000, 3600.0)
        sim = Simulator(cfg, NearestElevatorAllocator())
        start = time.perf_counter()
        result = sim.run(requests)
        elapsed = time.perf_counter() - start

        self.assertEqual(result.metrics["num_completed"], 1000.0)
        self.assertLess(elapsed, 2.0, f"Simulation took {elapsed:.3f}s (limit 2.0s)")

    def test_look_queue_ordering(self) -> None:
        """SimulatedElevator orders stops in LOOK order from current floor and direction."""
        spec = self.config.building.elevators[0]
        elev = SimulatedElevator(spec)
        elev.floor = 5
        elev.direction = 1
        elev.phase = ElevatorPhase.IDLE
        elev.waiting.append(Passenger("P1", "P1", 8, 10, 0.0, 0.0, 0.0, 70.0))
        elev.waiting.append(Passenger("P2", "P2", 2, 0, 0.0, 0.0, 0.0, 70.0))
        self.assertEqual(elev.planned_queue(), [8, 2])


if __name__ == "__main__":
    unittest.main()
