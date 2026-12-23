"""Abstract Allocator interface decoupling algorithms from the simulator."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.models import ElevatorSpec, ElevatorState, Request, Response, SimulationConfig


class Allocator(ABC):
    """Strategy interface implemented by local algorithms and hardware/network adapters."""

    name: str = "allocator"

    def __init__(self) -> None:
        self.config: SimulationConfig | None = None

    def initialize(self, config: SimulationConfig) -> None:
        """Store building and elevator specs before online requests begin."""
        self.config = config

    def _eligible(self, request: Request) -> list[ElevatorSpec]:
        """Return all elevators that serve both request.src and request.dst."""
        if self.config is None:
            raise RuntimeError("Allocator must be initialized with a SimulationConfig first.")
        return self.config.building.eligible_elevators(request.src, request.dst)

    @abstractmethod
    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        """Assign an eligible elevator to a single incoming request in real time."""
