"""Smart online elevator allocator wrapping the MicroPython-compatible smart_core."""

from __future__ import annotations

from src.models import ElevatorState, Request, Response, SimulationConfig

from . import smart_core
from .base import Allocator


class SmartCostAllocator(Allocator):
    """Minimizes marginal total time (new passenger + delay to assigned passengers)."""

    name: str = "smart"

    def __init__(self, overflow_penalty: float = 120.0) -> None:
        super().__init__()
        self.overflow_penalty = overflow_penalty
        self._params: dict[str, dict[str, float]] = {}
        self._assigned: dict[str, list[list]] = {}

    def initialize(self, config: SimulationConfig) -> None:
        super().initialize(config)
        self._params = {}
        self._assigned = {}
        for spec in config.building.elevators:
            self._params[spec.id] = {
                "v": spec.max_speed_floors_per_s,
                "a": spec.acceleration_floors_per_s2,
                "door_open": spec.door_open_s,
                "door_close": spec.door_close_s,
                "board": spec.boarding_time_s.mean,
                "max_persons": spec.max_persons,
                "max_weight_kg": spec.max_weight_kg,
            }
            self._assigned[spec.id] = []

    def _sync(self, states: list[ElevatorState]) -> None:
        """Reconcile the allocator's internal passenger model with reported ElevatorStates."""
        for st in states:
            entries = self._assigned.get(st.elevator_id)
            if entries is None:
                continue
            q = set(st.queue)
            if not q:
                self._assigned[st.elevator_id] = []
                continue
            has_riders = st.persons is None or st.persons > 0
            updated: list[list] = []
            for entry in entries:
                _pid, src, dst, status = entry
                if status == "waiting":
                    if src not in q:
                        if dst in q and has_riders:
                            entry[3] = "riding"
                            updated.append(entry)
                    else:
                        updated.append(entry)
                else:
                    if dst in q and has_riders:
                        updated.append(entry)
            self._assigned[st.elevator_id] = updated

    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        self._sync(states)
        state_by_id = {st.elevator_id: st for st in states}
        new_trip = (request.request_id, request.src, request.dst)

        candidates: list[tuple[float, str]] = []
        for spec in self._eligible(request):
            st = state_by_id[spec.id]
            if not st.queue:
                direction = 0
            elif st.queue[0] > st.floor:
                direction = 1
            elif st.queue[0] < st.floor:
                direction = -1
            else:
                direction = 0

            entries = self._assigned[spec.id]
            waiting = [(e[0], e[1], e[2]) for e in entries if e[3] == "waiting"]
            riders = [(e[0], e[2]) for e in entries if e[3] == "riding"]
            extra_persons = max(0, (st.persons or 0) - len(riders))
            cost = smart_core.marginal_cost(
                st.floor,
                direction,
                request.time_s,
                waiting,
                riders,
                new_trip,
                self._params[spec.id],
                overflow_penalty=self.overflow_penalty,
                extra_persons=extra_persons,
                initial_load_kg=st.load_kg,
            )
            candidates.append((cost, spec.id))

        chosen_id = smart_core.choose(candidates)
        self._assigned[chosen_id].append(
            [request.request_id, request.src, request.dst, "waiting"]
        )
        return Response(request_id=request.request_id, elevator_id=chosen_id)
