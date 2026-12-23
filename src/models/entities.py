"""Data models matching the shared CONTRACT.md JSON and CSV specifications."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass(frozen=True)
class Floors:
    """Set of floors, either originally specified as a range or an explicit list."""

    floors: tuple[int, ...]
    raw: dict[str, int] | list[int] | None = None

    @classmethod
    def from_raw(cls, raw: dict[str, int] | list[int]) -> Floors:
        """Create a Floors instance from either {"min": a, "max": b} or [f1, f2, ...]."""
        if isinstance(raw, dict):
            min_f = raw["min"]
            max_f = raw["max"]
            if max_f < min_f:
                raise ValueError(f"Floors range invalid: max ({max_f}) < min ({min_f}).")
            return cls(
                floors=tuple(range(min_f, max_f + 1)),
                raw={"min": min_f, "max": max_f},
            )
        if isinstance(raw, list):
            if not raw:
                raise ValueError("Floors array must contain at least one floor.")
            if len(set(raw)) != len(raw):
                raise ValueError("Floors array must not contain duplicate floors.")
            return cls(floors=tuple(sorted(raw)), raw=list(raw))
        raise TypeError(f"Unsupported Floors representation: {type(raw).__name__}.")

    def to_raw(self) -> dict[str, int] | list[int]:
        """Serialize back to the original contract representation (range dict or array)."""
        if self.raw is not None:
            if isinstance(self.raw, dict):
                return dict(self.raw)
            return list(self.raw)
        if self.floors == tuple(range(self.min_floor, self.max_floor + 1)):
            return {"min": self.min_floor, "max": self.max_floor}
        return list(self.floors)

    @property
    def min_floor(self) -> int:
        return self.floors[0]

    @property
    def max_floor(self) -> int:
        return self.floors[-1]

    def as_set(self) -> set[int]:
        return set(self.floors)

    def __contains__(self, item: object) -> bool:
        return item in self.floors

    def __iter__(self) -> Iterator[int]:
        return iter(self.floors)

    def __len__(self) -> int:
        return len(self.floors)


@dataclass(frozen=True)
class BoardingTimeSpec:
    """Parameters of the truncated normal boarding/alighting time distribution (seconds)."""

    mean: float
    std: float
    min: float

    def to_dict(self) -> dict[str, float]:
        return {"mean": self.mean, "std": self.std, "min": self.min}


@dataclass(frozen=True)
class BuildingMetadata:
    """Optional building metadata defined in CONTRACT.md §6."""

    building_type: str | None = None
    lobby_floor: int | None = None
    occupants: int | None = None
    timezone: str | None = None
    notes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if self.building_type is not None:
            result["building_type"] = self.building_type
        if self.lobby_floor is not None:
            result["lobby_floor"] = self.lobby_floor
        if self.occupants is not None:
            result["occupants"] = self.occupants
        if self.timezone is not None:
            result["timezone"] = self.timezone
        if self.notes is not None:
            result["notes"] = self.notes
        return result


@dataclass(frozen=True)
class ElevatorSpec:
    """Static specification of an elevator car defined in CONTRACT.md §7."""

    id: str
    floors: Floors
    initial_floor: int
    max_weight_kg: float
    max_persons: int
    door_open_s: float
    door_close_s: float
    max_speed_floors_per_s: float
    acceleration_floors_per_s2: float
    boarding_time_s: BoardingTimeSpec

    def serves(self, src: int, dst: int) -> bool:
        """Return True if this elevator stops at both src and dst."""
        return src in self.floors and dst in self.floors

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "floors": self.floors.to_raw(),
            "initial_floor": self.initial_floor,
            "max_weight_kg": self.max_weight_kg,
            "max_persons": self.max_persons,
            "door_open_s": self.door_open_s,
            "door_close_s": self.door_close_s,
            "max_speed_floors_per_s": self.max_speed_floors_per_s,
            "acceleration_floors_per_s2": self.acceleration_floors_per_s2,
            "boarding_time_s": self.boarding_time_s.to_dict(),
        }


@dataclass(frozen=True)
class Building:
    """Building definition containing floors, metadata, and elevators."""

    name: str
    floors: Floors
    elevators: tuple[ElevatorSpec, ...]
    address: str | None = None
    metadata: BuildingMetadata | None = None

    def get_elevator(self, elevator_id: str) -> ElevatorSpec | None:
        """Look up an elevator by its unique ID, or return None if not found."""
        for elevator in self.elevators:
            if elevator.id == elevator_id:
                return elevator
        return None

    def eligible_elevators(self, src: int, dst: int) -> list[ElevatorSpec]:
        """Return all elevators that serve both src and dst."""
        return [elev for elev in self.elevators if elev.serves(src, dst)]

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"name": self.name}
        if self.address is not None:
            result["address"] = self.address
        result["floors"] = self.floors.to_raw()
        if self.metadata is not None:
            result["metadata"] = self.metadata.to_dict()
        result["elevators"] = [elev.to_dict() for elev in self.elevators]
        return result


@dataclass(frozen=True)
class SimulationConfig:
    """Root configuration object matching CONTRACT.md §4."""

    seed: int
    building: Building

    def to_dict(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "building": self.building.to_dict(),
        }


@dataclass(frozen=True)
class ElevatorState:
    """Dynamic elevator status snapshot defined in CONTRACT.md §8."""

    elevator_id: str
    time_s: float
    floor: int
    queue: list[int] = field(default_factory=list)
    persons: int | None = None
    load_kg: float | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "elevator_id": self.elevator_id,
            "time_s": self.time_s,
            "floor": self.floor,
            "queue": list(self.queue),
        }
        if self.persons is not None:
            result["persons"] = self.persons
        if self.load_kg is not None:
            result["load_kg"] = self.load_kg
        return result


@dataclass(frozen=True)
class Request:
    """Single passenger destination-dispatch call defined in CONTRACT.md §9."""

    request_id: str
    time_s: float
    src: int
    dst: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "time_s": self.time_s,
            "src": self.src,
            "dst": self.dst,
        }


@dataclass(frozen=True)
class Response:
    """Allocator decision for a Request defined in CONTRACT.md §10."""

    request_id: str
    elevator_id: str

    def to_dict(self) -> dict[str, str]:
        return {
            "request_id": self.request_id,
            "elevator_id": self.elevator_id,
        }


@dataclass(frozen=True)
class OutputEvent:
    """Single row of output.csv defined in CONTRACT.md §12."""

    request_id: str
    time_s: float
    src: int
    dst: int
    elevator_id: str
    event: str
    floor: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "time_s": self.time_s,
            "src": self.src,
            "dst": self.dst,
            "elevator_id": self.elevator_id,
            "event": self.event,
            "floor": self.floor,
        }
