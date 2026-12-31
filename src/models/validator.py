"""Validation against configs/elevator-contract.schema.json and CONTRACT.md §13 rules."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .entities import (
    BoardingTimeSpec,
    Building,
    BuildingMetadata,
    ElevatorSpec,
    ElevatorState,
    Floors,
    OutputEvent,
    Request,
    Response,
    SimulationConfig,
)

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "configs" / "elevator-contract.schema.json"


class ContractValidationError(ValueError):
    """Raised when configuration, message, or CSV data violates CONTRACT.md."""


@lru_cache(maxsize=1)
def _load_schema() -> dict[str, Any]:
    with SCHEMA_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=16)
def _get_validator(def_name: str | None = None) -> Draft202012Validator:
    schema = _load_schema()
    if def_name is None:
        return Draft202012Validator(schema)
    sub_schema = {
        "$schema": schema["$schema"],
        "$ref": f"#/$defs/{def_name}",
        "$defs": schema["$defs"],
    }
    return Draft202012Validator(sub_schema)


def _validate_against_schema(data: Any, def_name: str | None = None) -> None:
    validator = _get_validator(def_name)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
    if errors:
        err = errors[0]
        location = ".".join(str(p) for p in err.absolute_path) or "<root>"
        target = def_name or "SimulationConfig"
        raise ContractValidationError(f"Schema validation failed for {target} at '{location}': {err.message}")


def _parse_floors(raw: dict[str, int] | list[int], label: str) -> Floors:
    try:
        return Floors.from_raw(raw)
    except (ValueError, TypeError) as exc:
        raise ContractValidationError(f"Invalid floors for {label}: {exc}") from exc


def validate_config(data: dict[str, Any]) -> SimulationConfig:
    """Validate a raw SimulationConfig dict against JSON Schema and CONTRACT.md §13."""
    _validate_against_schema(data, def_name=None)

    raw_building = data["building"]
    # Rule 4 (building floors range)
    building_floors = _parse_floors(raw_building["floors"], "building")
    building_floor_set = building_floors.as_set()

    metadata: BuildingMetadata | None = None
    if "metadata" in raw_building:
        raw_meta = raw_building["metadata"]
        metadata = BuildingMetadata(
            building_type=raw_meta.get("building_type"),
            lobby_floor=raw_meta.get("lobby_floor"),
            occupants=raw_meta.get("occupants"),
            timezone=raw_meta.get("timezone"),
            notes=raw_meta.get("notes"),
        )
        # Rule 7: lobby_floor must be one of the building's floors
        if metadata.lobby_floor is not None and metadata.lobby_floor not in building_floor_set:
            raise ContractValidationError(
                f"Rule 7 violation: lobby_floor ({metadata.lobby_floor}) is not in building floors."
            )

    seen_ids: set[str] = set()
    elevators: list[ElevatorSpec] = []
    for raw_elev in raw_building["elevators"]:
        elev_id = raw_elev["id"]
        # Rule 1: elevator IDs must be unique
        if elev_id in seen_ids:
            raise ContractValidationError(f"Rule 1 violation: duplicate elevator id '{elev_id}'.")
        seen_ids.add(elev_id)

        # Rule 4 (elevator floors range)
        elev_floors = _parse_floors(raw_elev["floors"], f"elevator '{elev_id}'")
        elev_floor_set = elev_floors.as_set()

        # Rule 2: elevator floors must be a subset of building floors
        if not elev_floor_set.issubset(building_floor_set):
            extra = sorted(elev_floor_set - building_floor_set)
            raise ContractValidationError(
                f"Rule 2 violation: elevator '{elev_id}' serves floors {extra} not in building floors."
            )

        # Rule 3: initial_floor must be in the elevator's own floors
        initial_floor = raw_elev["initial_floor"]
        if initial_floor not in elev_floor_set:
            raise ContractValidationError(
                f"Rule 3 violation: elevator '{elev_id}' initial_floor ({initial_floor}) "
                "is not in its served floors."
            )

        raw_bt = raw_elev["boarding_time_s"]
        boarding_spec = BoardingTimeSpec(
            mean=float(raw_bt["mean"]),
            std=float(raw_bt["std"]),
            min=float(raw_bt["min"]),
        )
        # Rule 5: boarding_time_s.min <= boarding_time_s.mean
        if boarding_spec.min > boarding_spec.mean:
            raise ContractValidationError(
                f"Rule 5 violation: elevator '{elev_id}' boarding_time_s.min ({boarding_spec.min}) "
                f"> mean ({boarding_spec.mean})."
            )

        elevators.append(
            ElevatorSpec(
                id=elev_id,
                floors=elev_floors,
                initial_floor=initial_floor,
                max_weight_kg=float(raw_elev["max_weight_kg"]),
                max_persons=int(raw_elev["max_persons"]),
                door_open_s=float(raw_elev["door_open_s"]),
                door_close_s=float(raw_elev["door_close_s"]),
                max_speed_floors_per_s=float(raw_elev["max_speed_floors_per_s"]),
                acceleration_floors_per_s2=float(raw_elev["acceleration_floors_per_s2"]),
                boarding_time_s=boarding_spec,
            )
        )

    building = Building(
        name=raw_building["name"],
        address=raw_building.get("address"),
        floors=building_floors,
        metadata=metadata,
        elevators=tuple(elevators),
    )
    return SimulationConfig(seed=int(data["seed"]), building=building)


def load_config(path: str | Path) -> SimulationConfig:
    """Load a JSON config file from disk and validate it against the contract."""
    config_path = Path(path)
    try:
        with config_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ContractValidationError(f"Invalid JSON in '{config_path}': {exc}") from exc
    return validate_config(data)


def validate_request(data: dict[str, Any] | Request, config: SimulationConfig) -> Request:
    """Validate a Request against schema and CONTRACT.md §13 rule 6."""
    raw = data.to_dict() if isinstance(data, Request) else data
    _validate_against_schema(raw, def_name="Request")

    req = (
        data
        if isinstance(data, Request)
        else Request(
            request_id=raw["request_id"],
            time_s=float(raw["time_s"]),
            src=int(raw["src"]),
            dst=int(raw["dst"]),
        )
    )

    # Rule 6: src != dst and at least one elevator serves both src and dst
    if req.src == req.dst:
        raise ContractValidationError(
            f"Rule 6 violation: request '{req.request_id}' has src == dst ({req.src})."
        )
    if not config.building.eligible_elevators(req.src, req.dst):
        raise ContractValidationError(
            f"Rule 6 violation: no elevator serves both src ({req.src}) and dst ({req.dst}) "
            f"for request '{req.request_id}'."
        )
    return req


def validate_requests(requests: list[Request], config: SimulationConfig) -> None:
    """Validate a list of Requests for schema, rule 6, unique IDs, and non-decreasing time_s.

    Ties on time_s may appear in any request_id order to stay compatible with external generators.
    """
    seen_ids: set[str] = set()
    prev_time: float | None = None
    for req in requests:
        validate_request(req, config)
        if req.request_id in seen_ids:
            raise ContractValidationError(f"Duplicate request_id '{req.request_id}'.")
        seen_ids.add(req.request_id)

        if prev_time is not None and req.time_s < prev_time:
            raise ContractValidationError(
                f"Requests are not sorted by time_s: {req.time_s} came after {prev_time}."
            )
        prev_time = req.time_s


def validate_response(
    data: dict[str, Any] | Response,
    request: Request,
    config: SimulationConfig,
) -> Response:
    """Validate an allocator Response against schema and CONTRACT.md §13 rule 8."""
    raw = data.to_dict() if isinstance(data, Response) else data
    _validate_against_schema(raw, def_name="Response")

    resp = (
        data
        if isinstance(data, Response)
        else Response(
            request_id=raw["request_id"],
            elevator_id=raw["elevator_id"],
        )
    )

    if resp.request_id != request.request_id:
        raise ContractValidationError(
            f"Response request_id '{resp.request_id}' does not match request '{request.request_id}'."
        )
    elevator = config.building.get_elevator(resp.elevator_id)
    if elevator is None:
        raise ContractValidationError(
            f"Response references unknown elevator_id '{resp.elevator_id}'."
        )
    # Rule 8: assigned elevator must serve both src and dst
    if not elevator.serves(request.src, request.dst):
        raise ContractValidationError(
            f"Rule 8 violation: elevator '{resp.elevator_id}' does not serve both "
            f"src ({request.src}) and dst ({request.dst}) for request '{request.request_id}'."
        )
    return resp


def validate_elevator_state(
    data: dict[str, Any] | ElevatorState,
    config: SimulationConfig,
) -> ElevatorState:
    """Validate an ElevatorState snapshot against schema and building elevator definitions."""
    raw = data.to_dict() if isinstance(data, ElevatorState) else data
    _validate_against_schema(raw, def_name="ElevatorState")

    state = (
        data
        if isinstance(data, ElevatorState)
        else ElevatorState(
            elevator_id=raw["elevator_id"],
            time_s=float(raw["time_s"]),
            floor=int(raw["floor"]),
            queue=list(raw["queue"]),
            persons=raw.get("persons"),
            load_kg=float(raw["load_kg"]) if "load_kg" in raw else None,
        )
    )

    elevator = config.building.get_elevator(state.elevator_id)
    if elevator is None:
        raise ContractValidationError(
            f"ElevatorState references unknown elevator_id '{state.elevator_id}'."
        )
    if state.floor not in elevator.floors:
        raise ContractValidationError(
            f"ElevatorState floor ({state.floor}) is not in elevator '{state.elevator_id}' floors."
        )
    invalid_queue = [f for f in state.queue if f not in elevator.floors]
    if invalid_queue:
        raise ContractValidationError(
            f"ElevatorState queue contains unserved floors {invalid_queue} "
            f"for elevator '{state.elevator_id}'."
        )
    return state


def validate_output_event(data: dict[str, Any] | OutputEvent) -> OutputEvent:
    """Validate an OutputEvent row against OutputCsvRow in the JSON Schema."""
    raw = data.to_dict() if isinstance(data, OutputEvent) else data
    _validate_against_schema(raw, def_name="OutputCsvRow")

    if isinstance(data, OutputEvent):
        return data
    return OutputEvent(
        request_id=raw["request_id"],
        time_s=float(raw["time_s"]),
        src=int(raw["src"]),
        dst=int(raw["dst"]),
        elevator_id=raw["elevator_id"],
        event=raw["event"],
        floor=int(raw["floor"]),
    )
