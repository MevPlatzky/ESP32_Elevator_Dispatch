"""Metrics calculation from passenger records or contract output.csv events."""

from __future__ import annotations

from collections import defaultdict

from src.models import OutputEvent

from .elevator_sim import Passenger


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
    """Compute contract-style metrics per request_id from any output.csv event stream."""
    by_id: dict[str, dict[str, float]] = defaultdict(dict)
    for ev in events:
        by_id[ev.request_id][ev.event] = ev.time_s

    waits: list[float] = []
    travels: list[float] = []
    totals: list[float] = []
    for times in by_id.values():
        if "ASSIGN" in times and "PICKUP" in times and "DROPOFF" in times:
            waits.append(times["PICKUP"] - times["ASSIGN"])
            travels.append(times["DROPOFF"] - times["PICKUP"])
            totals.append(times["DROPOFF"] - times["ASSIGN"])

    if not totals:
        return {
            "num_completed_requests": 0.0,
            "avg_wait_s": 0.0,
            "avg_travel_s": 0.0,
            "avg_total_s": 0.0,
            "max_total_s": 0.0,
            "sum_total_s": 0.0,
        }

    n = len(totals)
    return {
        "num_completed_requests": float(n),
        "avg_wait_s": round(sum(waits) / n, 3),
        "avg_travel_s": round(sum(travels) / n, 3),
        "avg_total_s": round(sum(totals) / n, 3),
        "max_total_s": round(max(totals), 3),
        "sum_total_s": round(sum(totals), 3),
    }
