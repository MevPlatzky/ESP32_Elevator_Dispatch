"""Single-elevator state machine and passenger tracking for the simulator."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from src.models import ElevatorSpec, ElevatorState, OutputEvent

from .physics import boarding_time_from_z, distance_at, travel_time_s

_EPS = 1e-9


class ElevatorPhase(Enum):
    """Lifecycle states of a simulated elevator car."""

    IDLE = "IDLE"
    MOVING = "MOVING"
    DOORS_OPENING = "DOORS_OPENING"
    BOARDING = "BOARDING"
    DOORS_CLOSING = "DOORS_CLOSING"


@dataclass
class Passenger:
    """Tracks one passenger across initial request, optional re-requests, and trip completion."""

    passenger_id: str
    request_id: str
    src: int
    dst: int
    original_time_s: float
    request_time_s: float
    z: float
    weight_kg: float
    elevator_id: str | None = None
    pickup_time_s: float | None = None
    dropoff_time_s: float | None = None
    boarding_time_s: float | None = None
    rerequests: int = 0


def _look_order(start_floor: int, direction: int, stops: set[int]) -> list[int]:
    """Sort `stops` in LOOK order starting from `start_floor` moving in `direction`."""
    if not stops:
        return []
    above = sorted(f for f in stops if f > start_floor)
    below = sorted((f for f in stops if f < start_floor), reverse=True)
    if direction == 0:
        nearest = min(stops, key=lambda f: (abs(f - start_floor), 0 if f >= start_floor else 1))
        direction = 1 if nearest >= start_floor else -1
    if direction > 0:
        return above + below
    return below + above


class SimulatedElevator:
    """Simulates one elevator car with committed travel segments, doors, and capacity limits."""

    def __init__(self, spec: ElevatorSpec) -> None:
        self.spec = spec
        self.floor: int = spec.initial_floor
        self.phase: ElevatorPhase = ElevatorPhase.IDLE
        self.direction: int = 0  # +1 up, -1 down, 0 idle
        self.next_event_time: float = math.inf
        self.waiting: list[Passenger] = []
        self.riders: list[Passenger] = []

        self.move_from: int = spec.initial_floor
        self.move_to: int = spec.initial_floor
        self.move_start: float = 0.0
        self.move_end: float = 0.0

    @property
    def persons(self) -> int:
        return len(self.riders)

    @property
    def load_kg(self) -> float:
        return sum(p.weight_kg for p in self.riders)

    def _fits(self, passenger: Passenger) -> bool:
        return (
            len(self.riders) + 1 <= self.spec.max_persons
            and self.load_kg + passenger.weight_kg <= self.spec.max_weight_kg + _EPS
        )

    def stops(self) -> set[int]:
        """All distinct floors with waiting pickups or riding dropoffs."""
        result = {p.src for p in self.waiting}
        result.update(p.dst for p in self.riders)
        return result

    def _actionable_stops(self) -> set[int]:
        """Stops where someone can actually alight or board given current capacity."""
        result = {p.dst for p in self.riders}
        for p in self.waiting:
            if p.src != self.floor or self._fits(p):
                result.add(p.src)
        return result

    def planned_queue(self) -> list[int]:
        """Return ordered upcoming stops in LOOK order for ElevatorState reporting."""
        all_stops = self.stops()
        if not all_stops:
            return []

        if self.phase == ElevatorPhase.MOVING:
            remaining = all_stops - {self.move_to}
            return [self.move_to] + _look_order(self.move_to, self.direction, remaining)

        ordered: list[int] = []
        remaining = set(all_stops)
        if self.floor in remaining and self.phase != ElevatorPhase.BOARDING:
            ordered.append(self.floor)
            remaining.discard(self.floor)
        elif self.phase == ElevatorPhase.BOARDING:
            remaining.discard(self.floor)
        ordered.extend(_look_order(self.floor, self.direction, remaining))
        return ordered

    def position(self, t: float) -> float:
        """Continuous floor position at simulation time `t`."""
        if self.phase != ElevatorPhase.MOVING:
            return float(self.floor)
        dist = abs(self.move_to - self.move_from)
        sign = 1.0 if self.move_to >= self.move_from else -1.0
        covered = distance_at(
            t - self.move_start,
            dist,
            self.spec.max_speed_floors_per_s,
            self.spec.acceleration_floors_per_s2,
        )
        return self.move_from + sign * covered

    def reported_floor(self, t: float) -> int:
        """Last served floor passed in the current travel direction (always in spec.floors)."""
        if self.phase != ElevatorPhase.MOVING:
            return self.floor
        pos = self.position(t)
        served = self.spec.floors.floors
        if self.move_to >= self.move_from:
            passed = [f for f in served if f <= pos + _EPS]
            return passed[-1] if passed else served[0]
        passed = [f for f in served if f >= pos - _EPS]
        return passed[0] if passed else served[-1]

    def state(self, t: float) -> ElevatorState:
        """Build a contract-compliant ElevatorState snapshot at time `t`."""
        return ElevatorState(
            elevator_id=self.spec.id,
            time_s=t,
            floor=self.reported_floor(t),
            queue=self.planned_queue(),
            persons=self.persons,
            load_kg=round(self.load_kg, 3),
        )

    def _board_passenger(self, p: Passenger, t: float) -> OutputEvent:
        p.pickup_time_s = t
        p.boarding_time_s = boarding_time_from_z(self.spec.boarding_time_s, p.z)
        self.riders.append(p)
        return OutputEvent(
            request_id=p.request_id,
            time_s=t,
            src=p.src,
            dst=p.dst,
            elevator_id=self.spec.id,
            event="PICKUP",
            floor=self.floor,
        )

    def assign(self, passenger: Passenger, t: float) -> list[OutputEvent]:
        """Assign a passenger to this elevator. Never rejects at assign time."""
        if (
            self.phase == ElevatorPhase.BOARDING
            and passenger.src == self.floor
            and self._fits(passenger)
        ):
            event = self._board_passenger(passenger, t)
            self.next_event_time += passenger.boarding_time_s or 0.0
            return [event]

        self.waiting.append(passenger)
        if self.phase == ElevatorPhase.IDLE:
            self._plan_next(t)
        return []

    def _plan_next(self, t: float) -> None:
        all_stops = self.stops()
        if not all_stops:
            self.phase = ElevatorPhase.IDLE
            self.direction = 0
            self.next_event_time = math.inf
            return

        actionable = self._actionable_stops()
        if not actionable:
            # All remaining stops are at the current floor but passengers do not fit.
            # This should not happen when riders are present because some rider must have dst != floor.
            self.phase = ElevatorPhase.IDLE
            self.direction = 0
            self.next_event_time = math.inf
            return

        if self.floor in actionable:
            self.phase = ElevatorPhase.DOORS_OPENING
            self.next_event_time = t + self.spec.door_open_s
            return

        candidates = _look_order(self.floor, self.direction, actionable)
        target = candidates[0]
        self.direction = 1 if target > self.floor else -1
        self.move_from = self.floor
        self.move_to = target
        self.move_start = t
        travel = travel_time_s(
            abs(target - self.floor),
            self.spec.max_speed_floors_per_s,
            self.spec.acceleration_floors_per_s2,
        )
        self.move_end = t + travel
        self.phase = ElevatorPhase.MOVING
        self.next_event_time = self.move_end

    def advance(self, t: float) -> tuple[list[OutputEvent], list[Passenger]]:
        """Process the scheduled phase transition due at time `t`."""
        events: list[OutputEvent] = []
        rejected: list[Passenger] = []

        if self.phase == ElevatorPhase.MOVING:
            self.floor = self.move_to
            self.phase = ElevatorPhase.DOORS_OPENING
            self.next_event_time = t + self.spec.door_open_s
            return events, rejected

        if self.phase == ElevatorPhase.DOORS_OPENING:
            dwell = 0.0

            # 1. Alight riders whose destination is this floor (in rider order).
            remaining_riders: list[Passenger] = []
            for p in self.riders:
                if p.dst == self.floor:
                    p.dropoff_time_s = t
                    dwell += p.boarding_time_s or 0.0
                    events.append(
                        OutputEvent(
                            request_id=p.request_id,
                            time_s=t,
                            src=p.src,
                            dst=p.dst,
                            elevator_id=self.spec.id,
                            event="DROPOFF",
                            floor=self.floor,
                        )
                    )
                else:
                    remaining_riders.append(p)
            self.riders = remaining_riders

            # 2. Board waiting passengers at this floor in (request_time_s, request_id) order.
            to_board = sorted(
                (p for p in self.waiting if p.src == self.floor),
                key=lambda p: (p.request_time_s, p.request_id),
            )
            self.waiting = [p for p in self.waiting if p.src != self.floor]
            for p in to_board:
                if self._fits(p):
                    events.append(self._board_passenger(p, t))
                    dwell += p.boarding_time_s or 0.0
                else:
                    rejected.append(p)

            self.phase = ElevatorPhase.BOARDING
            self.next_event_time = t + dwell
            return events, rejected

        if self.phase == ElevatorPhase.BOARDING:
            self.phase = ElevatorPhase.DOORS_CLOSING
            self.next_event_time = t + self.spec.door_close_s
            return events, rejected

        if self.phase == ElevatorPhase.DOORS_CLOSING:
            self._plan_next(t)
            return events, rejected

        return events, rejected
