"""Baseline online allocation algorithms for benchmarking comparisons."""

from __future__ import annotations

from src.models import ElevatorState, Request, Response, SimulationConfig

from .base import Allocator


class NearestElevatorAllocator(Allocator):
    """Assigns the eligible elevator closest to `src`, breaking ties by queue length and ID."""

    name: str = "nearest"

    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        eligible_ids = {elev.id for elev in self._eligible(request)}
        candidates = [s for s in states if s.elevator_id in eligible_ids]
        best = min(
            candidates,
            key=lambda s: (abs(s.floor - request.src), len(s.queue), s.elevator_id),
        )
        return Response(request_id=request.request_id, elevator_id=best.elevator_id)


class RoundRobinAllocator(Allocator):
    """Cycles deterministically across eligible elevators in config order."""

    name: str = "round_robin"

    def __init__(self) -> None:
        super().__init__()
        self._counter: int = 0

    def initialize(self, config: SimulationConfig) -> None:
        super().initialize(config)
        self._counter = 0

    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        eligible = self._eligible(request)
        chosen = eligible[self._counter % len(eligible)]
        self._counter += 1
        return Response(request_id=request.request_id, elevator_id=chosen.id)
