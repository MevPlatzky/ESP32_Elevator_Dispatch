"""Discrete-event elevator simulator engine."""

from __future__ import annotations

import heapq
import math
import random
import time
from dataclasses import dataclass
from typing import Callable

from src.algorithms.base import Allocator
from src.models import (
    ElevatorState,
    OutputEvent,
    Request,
    SimulationConfig,
    validate_response,
)

from .elevator_sim import Passenger, SimulatedElevator
from .metrics import passenger_metrics

_EPS = 1e-9


@dataclass(frozen=True)
class SimulatorParams:
    """Simulator-side passenger weight parameters and safety guard."""

    passenger_weight_mean_kg: float = 75.0
    passenger_weight_std_kg: float = 12.0
    passenger_weight_min_kg: float = 40.0
    max_extra_time_s: float = 86400.0


@dataclass
class SimulationResult:
    """Final output of a simulation run."""

    events: list[OutputEvent]
    passengers: list[Passenger]
    metrics: dict[str, float]
    algorithm: str


class Simulator:
    """Runs an online, deterministic, discrete-event simulation for a Building and Allocator."""

    def __init__(
        self,
        config: SimulationConfig,
        allocator: Allocator,
        params: SimulatorParams | None = None,
    ) -> None:
        self.config = config
        self.allocator = allocator
        self.params = params if params is not None else SimulatorParams()

        self.clock: float = 0.0
        self.elevators: list[SimulatedElevator] = []
        self._elevators_by_id: dict[str, SimulatedElevator] = {}
        self._heap: list[tuple[float, int, Passenger]] = []
        self._seq: int = 0
        self._event_records: list[tuple[float, int, OutputEvent]] = []
        self._event_seq: int = 0
        self.passengers: list[Passenger] = []
        self._last_request_time: float = 0.0
        self._stopped: bool = False

        self.reset()

    def reset(self) -> None:
        """Reset all simulation state to t=0 and re-initialize the allocator."""
        self.clock = 0.0
        self.elevators = [SimulatedElevator(spec) for spec in self.config.building.elevators]
        self._elevators_by_id = {e.spec.id: e for e in self.elevators}
        self._heap = []
        self._seq = 0
        self._event_records = []
        self._event_seq = 0
        self.passengers = []
        self._last_request_time = 0.0
        self._stopped = False
        self.allocator.initialize(self.config)

    def _record_event(self, event: OutputEvent) -> None:
        self._event_records.append((event.time_s, self._event_seq, event))
        self._event_seq += 1

    def _push_request(self, time_s: float, passenger: Passenger) -> None:
        heapq.heappush(self._heap, (time_s, self._seq, passenger))
        self._seq += 1

    def load(self, requests: list[Request]) -> None:
        """Reset the simulator and enqueue all requests with seeded per-passenger attributes.

        Per-passenger boarding `z` and weight draws happen up front so every allocator
        faces the exact same passengers (fair comparison).
        """
        self.reset()
        rng = random.Random(self.config.seed)
        max_t = 0.0
        for req in requests:
            z = rng.gauss(0.0, 1.0)
            weight = max(
                self.params.passenger_weight_min_kg,
                rng.gauss(
                    self.params.passenger_weight_mean_kg,
                    self.params.passenger_weight_std_kg,
                ),
            )
            passenger = Passenger(
                passenger_id=req.request_id,
                request_id=req.request_id,
                src=req.src,
                dst=req.dst,
                original_time_s=req.time_s,
                request_time_s=req.time_s,
                z=z,
                weight_kg=weight,
            )
            self.passengers.append(passenger)
            self._push_request(req.time_s, passenger)
            if req.time_s > max_t:
                max_t = req.time_s
        self._last_request_time = max_t

    def get_states(self) -> list[ElevatorState]:
        """Return dynamic ElevatorState snapshots for all elevators at the current clock."""
        return [e.state(self.clock) for e in self.elevators]

    def snapshot(self) -> dict:
        """Return a continuous-position snapshot suitable for GUI visualization."""
        return {
            "time_s": self.clock,
            "elevators": [
                {
                    "id": e.spec.id,
                    "position": e.position(self.clock),
                    "phase": e.phase.value,
                    "direction": e.direction,
                    "persons": e.persons,
                    "load_kg": round(e.load_kg, 3),
                    "queue": e.planned_queue(),
                }
                for e in self.elevators
            ],
        }

    def stop(self) -> None:
        """Request early termination of a running simulation loop."""
        self._stopped = True

    def step(self) -> bool:
        """Advance the simulation by one event timestamp. Returns False when no events remain."""
        t_req = self._heap[0][0] if self._heap else math.inf
        t_el = min((e.next_event_time for e in self.elevators), default=math.inf)
        t = min(t_req, t_el)
        if math.isinf(t):
            return False

        if t > self._last_request_time + self.params.max_extra_time_s:
            raise RuntimeError(
                f"Simulation exceeded safety limit ({self.params.max_extra_time_s}s after last request)."
            )

        self.clock = t

        # 1. Process all requests arriving at timestamp t (strictly online, one at a time).
        while self._heap and self._heap[0][0] <= t + _EPS:
            _, _, passenger = heapq.heappop(self._heap)
            states = self.get_states()
            req = Request(
                request_id=passenger.request_id,
                time_s=t,
                src=passenger.src,
                dst=passenger.dst,
            )
            resp = self.allocator.allocate(req, states)
            validated = validate_response(resp, req, self.config)

            self._record_event(
                OutputEvent(
                    request_id=req.request_id,
                    time_s=t,
                    src=req.src,
                    dst=req.dst,
                    elevator_id=validated.elevator_id,
                    event="ASSIGN",
                    floor=req.src,
                )
            )
            passenger.elevator_id = validated.elevator_id
            assigned_events = self._elevators_by_id[validated.elevator_id].assign(passenger, t)
            for ev in assigned_events:
                self._record_event(ev)

        # 2. Advance all elevators due at timestamp t (in config order).
        for elev in self.elevators:
            while elev.next_event_time <= t + _EPS:
                events, rejected = elev.advance(t)
                for ev in events:
                    self._record_event(ev)
                for passenger in rejected:
                    passenger.rerequests += 1
                    passenger.request_id = f"{passenger.passenger_id}-r{passenger.rerequests}"
                    passenger.request_time_s = t
                    passenger.elevator_id = None
                    self._push_request(t, passenger)

        return True

    def run(
        self,
        requests: list[Request],
        speed_multiplier: float = 0.0,
        on_step: Callable[[Simulator], None] | None = None,
    ) -> SimulationResult:
        """Load requests and run until completion or stop()."""
        self.load(requests)
        prev_t = 0.0
        while not self._stopped:
            if not self.step():
                break
            if speed_multiplier > 0.0:
                dt = self.clock - prev_t
                if dt > 0.0:
                    time.sleep(dt / speed_multiplier)
            prev_t = self.clock
            if on_step is not None:
                on_step(self)

        sorted_events = [
            ev for _, _, ev in sorted(self._event_records, key=lambda item: (item[0], item[1]))
        ]
        metrics = passenger_metrics(self.passengers)
        return SimulationResult(
            events=sorted_events,
            passengers=list(self.passengers),
            metrics=metrics,
            algorithm=self.allocator.name,
        )

    start = run
