"""Allocator registry and public exports."""

from __future__ import annotations

from .base import Allocator
from .baseline import NearestElevatorAllocator, RoundRobinAllocator
from .esp32_client import ESP32CommunicationError, ESP32HttpAllocator
from .smart import SmartCostAllocator

ALGORITHMS: dict[str, type[Allocator]] = {
    NearestElevatorAllocator.name: NearestElevatorAllocator,
    RoundRobinAllocator.name: RoundRobinAllocator,
    SmartCostAllocator.name: SmartCostAllocator,
    ESP32HttpAllocator.name: ESP32HttpAllocator,
}


def create_allocator(name: str, **kwargs) -> Allocator:
    """Instantiate a registered allocator by name."""
    cls = ALGORITHMS.get(name)
    if cls is None:
        raise ValueError(f"Unknown algorithm '{name}'. Available: {sorted(ALGORITHMS)}.")
    return cls(**kwargs)


__all__ = [
    "ALGORITHMS",
    "Allocator",
    "ESP32CommunicationError",
    "ESP32HttpAllocator",
    "NearestElevatorAllocator",
    "RoundRobinAllocator",
    "SmartCostAllocator",
    "create_allocator",
]
