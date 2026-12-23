"""Deterministic, seed-based request generator matching CONTRACT.md."""

from __future__ import annotations

import random

from src.models import Request, SimulationConfig, validate_requests

PATTERNS: tuple[str, ...] = ("auto", "uniform", "up_peak", "down_peak", "mixed")

_AUTO_PATTERN_BY_BUILDING_TYPE: dict[str, str] = {
    "office": "up_peak",
    "residential": "mixed",
    "hotel": "mixed",
    "hospital": "uniform",
    "mixed": "mixed",
}


class RequestGenerator:
    """Generates valid, sorted, deterministic passenger requests from a SimulationConfig."""

    def __init__(self, config: SimulationConfig, seed: int | None = None) -> None:
        self.config = config
        self.seed = config.seed if seed is None else seed
        self._rng = random.Random(self.seed)

        building = config.building
        if building.metadata is not None and building.metadata.lobby_floor is not None:
            self.lobby = building.metadata.lobby_floor
        elif 0 in building.floors:
            self.lobby = 0
        else:
            self.lobby = building.floors.min_floor

        # Precompute, for every building floor f, all floors g != f reachable via some elevator.
        reachable_sets: dict[int, set[int]] = {}
        for floor in building.floors:
            targets: set[int] = set()
            for elev in building.elevators:
                if floor in elev.floors:
                    targets.update(elev.floors.floors)
            targets.discard(floor)
            if targets:
                reachable_sets[floor] = targets

        self.reachable: dict[int, tuple[int, ...]] = {
            f: tuple(sorted(targets)) for f, targets in reachable_sets.items()
        }
        self.src_floors: tuple[int, ...] = tuple(sorted(self.reachable))
        self._floors_to_lobby: tuple[int, ...] = tuple(
            f for f in self.src_floors if self.lobby in self.reachable[f]
        )

    def resolve_pattern(self, pattern: str) -> str:
        """Resolve 'auto' using building_type metadata, or validate an explicit pattern name."""
        if pattern not in PATTERNS:
            raise ValueError(f"Unknown pattern '{pattern}'. Expected one of {PATTERNS}.")
        if pattern != "auto":
            return pattern
        building_type = (
            self.config.building.metadata.building_type
            if self.config.building.metadata is not None
            else None
        )
        return _AUTO_PATTERN_BY_BUILDING_TYPE.get(building_type or "mixed", "mixed")

    def _pick_interfloor(self) -> tuple[int, int]:
        src = self._rng.choice(self.src_floors)
        dst = self._rng.choice(self.reachable[src])
        return src, dst

    def _pick_up_from_lobby(self) -> tuple[int, int]:
        if self.lobby not in self.reachable:
            return self._pick_interfloor()
        return self.lobby, self._rng.choice(self.reachable[self.lobby])

    def _pick_down_to_lobby(self) -> tuple[int, int]:
        if not self._floors_to_lobby:
            return self._pick_interfloor()
        return self._rng.choice(self._floors_to_lobby), self.lobby

    def _pick_pair(self, kind: str) -> tuple[int, int]:
        r = self._rng.random()
        if kind == "up_peak":
            return self._pick_up_from_lobby() if r < 0.85 else self._pick_interfloor()
        if kind == "down_peak":
            return self._pick_down_to_lobby() if r < 0.85 else self._pick_interfloor()
        if kind == "mixed":
            if r < 0.40:
                return self._pick_up_from_lobby()
            if r < 0.80:
                return self._pick_down_to_lobby()
            return self._pick_interfloor()
        return self._pick_interfloor()

    def generate(
        self,
        num_requests: int,
        duration_s: float,
        pattern: str = "auto",
    ) -> list[Request]:
        """Generate a validated, time-sorted list of Requests using the generator's seed."""
        if num_requests < 1:
            raise ValueError(f"num_requests must be >= 1, got {num_requests}.")
        if duration_s <= 0:
            raise ValueError(f"duration_s must be > 0, got {duration_s}.")
        if not self.src_floors:
            raise ValueError("Building has no reachable floor pairs for any elevator.")

        resolved = self.resolve_pattern(pattern)
        # Reset RNG at the start so repeated calls on the same instance are identical.
        self._rng = random.Random(self.seed)

        times = sorted(round(self._rng.uniform(0.0, duration_s), 2) for _ in range(num_requests))
        width = max(5, len(str(num_requests)))
        requests: list[Request] = []
        for idx, time_s in enumerate(times, start=1):
            src, dst = self._pick_pair(resolved)
            requests.append(
                Request(
                    request_id=f"R{idx:0{width}d}",
                    time_s=time_s,
                    src=src,
                    dst=dst,
                )
            )

        validate_requests(requests, self.config)
        return requests


def generate_requests(
    config: SimulationConfig,
    num_requests: int,
    duration_s: float,
    pattern: str = "auto",
    seed: int | None = None,
) -> list[Request]:
    """Convenience wrapper to generate validated requests in a single call."""
    return RequestGenerator(config, seed=seed).generate(
        num_requests=num_requests,
        duration_s=duration_s,
        pattern=pattern,
    )
