"""Metrics calculation from passenger records or contract output.csv events."""

from __future__ import annotations

import re
from collections import defaultdict

from src.models import OutputEvent

from .elevator_sim import Passenger

_REREQUEST_SUFFIX = re.compile(r"-r\d+$")


def _base_request_id(request_id: str) -> str:
    """Strip simulator re-request suffix ('-rN') to get the original passenger request_id."""
    return _REREQUEST_SUFFIX.sub("", request_id)


def passenger_metrics(passengers: list[Passenger]) -> dict[str, float]:
    """Compute summary metrics over all passengers (wait/travel/total measured end-to-end)."""
    completed = [
        p for p in passengers if p.pickup_time_s is not None and p.dropoff_time_s is not None
    ]
    total_rerequests = sum(p.rerequests for p in passengers)
    if not completed:
        return {
            "num_passengers": float(len(passengers)),
            "num_completed": 0.0,
            "num_rerequests": float(total_rerequests),
            "avg_wait_s": 0.0,
            "avg_travel_s": 0.0,
            "avg_total_s": 0.0,
            "max_total_s": 0.0,
            "sum_total_s": 0.0,
        }

    waits = [p.pickup_time_s - p.original_time_s for p in completed]  # type: ignore[operator]
    travels = [p.dropoff_time_s - p.pickup_time_s for p in completed]  # type: ignore[operator]
    totals = [p.dropoff_time_s - p.original_time_s for p in completed]  # type: ignore[operator]
    n = len(completed)
    return {
        "num_passengers": float(len(passengers)),
        "num_completed": float(n),
        "num_rerequests": float(total_rerequests),
        "avg_wait_s": round(sum(waits) / n, 3),
        "avg_travel_s": round(sum(travels) / n, 3),
        "avg_total_s": round(sum(totals) / n, 3),
        "max_total_s": round(max(totals), 3),
        "sum_total_s": round(sum(totals), 3),
    }


def metrics_from_events(events: list[OutputEvent]) -> dict[str, float]:
    """Compute end-to-end metrics per passenger from any output.csv event stream.

    Re-request attempts (`<id>-rN`) are merged under their original base request ID so that
    wait time and total time include the initial ASSIGN before any full-elevator rejection.
    """
    first_assign: dict[str, float] = {}
    assign_counts: dict[str, int] = defaultdict(int)
    pickup_time: dict[str, float] = {}
    dropoff_time: dict[str, float] = {}

    for ev in events:
        base_id = _base_request_id(ev.request_id)
        if ev.event == "ASSIGN":
            assign_counts[base_id] += 1
            if base_id not in first_assign or ev.time_s < first_assign[base_id]:
                first_assign[base_id] = ev.time_s
        elif ev.event == "PICKUP":
            pickup_time[base_id] = ev.time_s
        elif ev.event == "DROPOFF":
            dropoff_time[base_id] = ev.time_s

    waits: list[float] = []
    travels: list[float] = []
    totals: list[float] = []
    total_rerequests = sum(max(0, c - 1) for c in assign_counts.values())

    for base_id, t_assign in first_assign.items():
        if base_id in pickup_time and base_id in dropoff_time:
            t_pickup = pickup_time[base_id]
            t_dropoff = dropoff_time[base_id]
            waits.append(t_pickup - t_assign)
            travels.append(t_dropoff - t_pickup)
            totals.append(t_dropoff - t_assign)

    if not totals:
        return {
            "num_completed_requests": 0.0,
            "num_rerequests": float(total_rerequests),
            "avg_wait_s": 0.0,
            "avg_travel_s": 0.0,
            "avg_total_s": 0.0,
            "max_total_s": 0.0,
            "sum_total_s": 0.0,
        }

    n = len(totals)
    return {
        "num_completed_requests": float(n),
        "num_rerequests": float(total_rerequests),
        "avg_wait_s": round(sum(waits) / n, 3),
        "avg_travel_s": round(sum(travels) / n, 3),
        "avg_total_s": round(sum(totals) / n, 3),
        "max_total_s": round(max(totals), 3),
        "sum_total_s": round(sum(totals), 3),
    }
