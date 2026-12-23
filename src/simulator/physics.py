"""Elevator kinematics and boarding time formulas matching CONTRACT.md §7."""

from __future__ import annotations

import math

from src.models import BoardingTimeSpec


def travel_time_s(distance_floors: float, max_speed: float, accel: float) -> float:
    """Compute exact travel time (seconds) between two stops, starting and ending at rest.

    Uses constant acceleration/deceleration `accel` and capped cruise speed `max_speed`.
    """
    d = float(distance_floors)
    if d <= 0.0:
        return 0.0
    v = float(max_speed)
    a = float(accel)
    d_crit = (v * v) / a
    if d < d_crit:
        # Triangular profile: accelerate halfway, then decelerate immediately.
        return 2.0 * math.sqrt(d / a)
    # Trapezoidal profile: accelerate to max_speed, cruise, then decelerate.
    return (d / v) + (v / a)


def distance_at(t: float, distance_floors: float, max_speed: float, accel: float) -> float:
    """Compute distance covered `t` seconds into a segment of length `distance_floors`."""
    d = float(distance_floors)
    if d <= 0.0:
        return 0.0
    v = float(max_speed)
    a = float(accel)
    total = travel_time_s(d, v, a)
    if t <= 0.0:
        return 0.0
    if t >= total:
        return d

    d_crit = (v * v) / a
    if d < d_crit:
        t_half = math.sqrt(d / a)
        if t <= t_half:
            return 0.5 * a * t * t
        rem = total - t
        return d - 0.5 * a * rem * rem

    t_accel = v / a
    d_accel = 0.5 * a * t_accel * t_accel
    if t < t_accel:
        return 0.5 * a * t * t
    if t < total - t_accel:
        return d_accel + v * (t - t_accel)
    rem = total - t
    return d - 0.5 * a * rem * rem


def boarding_time_from_z(spec: BoardingTimeSpec, z: float) -> float:
    """Compute a single passenger's boarding/alighting time from a standard normal draw `z`."""
    return max(spec.min, spec.mean + spec.std * z)
