"""CSV readers and writers matching CONTRACT.md §11 (requests.csv) and §12 (output.csv)."""

from __future__ import annotations

import csv
from pathlib import Path

from .entities import OutputEvent, Request, SimulationConfig
from .validator import (
    ContractValidationError,
    validate_output_event,
    validate_requests,
)

REQUESTS_HEADER = ["request_id", "time_s", "src", "dst"]
OUTPUT_HEADER = ["request_id", "time_s", "src", "dst", "elevator_id", "event", "floor"]


def _format_time(value: float) -> str:
    """Format a timestamp in decimal notation without scientific notation."""
    return f"{value:.2f}"


def read_requests_csv(
    path: str | Path,
    config: SimulationConfig | None = None,
) -> list[Request]:
    """Read and optionally validate a requests.csv file."""
    csv_path = Path(path)
    requests: list[Request] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != REQUESTS_HEADER:
            raise ContractValidationError(
                f"Invalid requests.csv header: expected {REQUESTS_HEADER}, got {header}."
            )
        for line_num, row in enumerate(reader, start=2):
            if len(row) != 4:
                raise ContractValidationError(
                    f"Invalid requests.csv row at line {line_num}: expected 4 columns, got {len(row)}."
                )
            try:
                req = Request(
                    request_id=row[0].strip(),
                    time_s=float(row[1]),
                    src=int(row[2]),
                    dst=int(row[3]),
                )
            except ValueError as exc:
                raise ContractValidationError(
                    f"Invalid numeric value in requests.csv at line {line_num}: {exc}"
                ) from exc
            requests.append(req)

    if config is not None:
        validate_requests(requests, config)
    return requests


def write_requests_csv(requests: list[Request], path: str | Path) -> None:
    """Write requests sorted by (time_s, request_id) to a UTF-8 CSV file per CONTRACT.md §11."""
    csv_path = Path(path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    sorted_requests = sorted(requests, key=lambda r: (r.time_s, r.request_id))
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(REQUESTS_HEADER)
        for req in sorted_requests:
            writer.writerow([req.request_id, _format_time(req.time_s), req.src, req.dst])


def read_output_csv(path: str | Path) -> list[OutputEvent]:
    """Read and validate an output.csv file."""
    csv_path = Path(path)
    events: list[OutputEvent] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != OUTPUT_HEADER:
            raise ContractValidationError(
                f"Invalid output.csv header: expected {OUTPUT_HEADER}, got {header}."
            )
        for line_num, row in enumerate(reader, start=2):
            if len(row) != 7:
                raise ContractValidationError(
                    f"Invalid output.csv row at line {line_num}: expected 7 columns, got {len(row)}."
                )
            try:
                event = OutputEvent(
                    request_id=row[0].strip(),
                    time_s=float(row[1]),
                    src=int(row[2]),
                    dst=int(row[3]),
                    elevator_id=row[4].strip(),
                    event=row[5].strip(),
                    floor=int(row[6]),
                )
            except ValueError as exc:
                raise ContractValidationError(
                    f"Invalid numeric value in output.csv at line {line_num}: {exc}"
                ) from exc
            validate_output_event(event)
            events.append(event)
    return events


def write_output_csv(events: list[OutputEvent], path: str | Path) -> None:
    """Write simulator OutputEvent rows to a UTF-8 CSV file."""
    csv_path = Path(path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(OUTPUT_HEADER)
        for ev in events:
            validate_output_event(ev)
            writer.writerow([
                ev.request_id,
                _format_time(ev.time_s),
                ev.src,
                ev.dst,
                ev.elevator_id,
                ev.event,
                ev.floor,
            ])
