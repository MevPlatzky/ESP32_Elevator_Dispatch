"""Allocator registry and public exports."""

from __future__ import annotations

from .base import Allocator
from .baseline import NearestElevatorAllocator, RoundRobinAllocator
from .smart import SmartCostAllocator

ALGORITHMS: dict[str, type[Allocator]] = {
    NearestElevatorAllocator.name: NearestElevatorAllocator,
    RoundRobinAllocator.name: RoundRobinAllocator,
    SmartCostAllocator.name: SmartCostAllocator,
}


def create_allocator(name: str) -> Allocator:
    """Instantiate a registered allocator by name."""
    cls = ALGORITHMS.get(name)
    if cls is None:
        raise ValueError(f"Unknown algorithm '{name}'. Available: {sorted(ALGORITHMS)}.")
    return cls()


__all__ = [
    "ALGORITHMS",
    "Allocator",
    "NearestElevatorAllocator",
    "RoundRobinAllocator",
    "SmartCostAllocator",
    "create_allocator",
]
