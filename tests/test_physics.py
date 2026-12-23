"""Unit tests for elevator kinematics and boarding time formulas (TC-05)."""

from __future__ import annotations

import math
import unittest

from src.models import BoardingTimeSpec
from src.simulator import boarding_time_from_z, distance_at, travel_time_s


class TestPhysics(unittest.TestCase):
    def test_travel_time_zero_distance(self) -> None:
        self.assertEqual(travel_time_s(0, 0.8, 0.3), 0.0)
        self.assertEqual(travel_time_s(-3, 0.8, 0.3), 0.0)

    def test_travel_time_triangular_and_trapezoidal(self) -> None:
        """E1 (v=0.8, a=0.3): d=1 is triangular, d=7 is trapezoidal."""
        self.assertAlmostEqual(travel_time_s(1, 0.8, 0.3), 2.0 * math.sqrt(1.0 / 0.3), places=3)
        self.assertAlmostEqual(travel_time_s(1, 0.8, 0.3), 3.6515, places=3)
        self.assertAlmostEqual(travel_time_s(7, 0.8, 0.3), 7.0 / 0.8 + 0.8 / 0.3, places=3)
        self.assertAlmostEqual(travel_time_s(7, 0.8, 0.3), 11.4167, places=3)

    def test_travel_time_continuity_at_d_crit(self) -> None:
        v, a = 0.8, 0.3
        d_crit = (v * v) / a
        expected = 2.0 * v / a
        self.assertAlmostEqual(travel_time_s(d_crit - 1e-9, v, a), expected, places=6)
        self.assertAlmostEqual(travel_time_s(d_crit, v, a), expected, places=6)
        self.assertAlmostEqual(travel_time_s(d_crit + 1e-9, v, a), expected, places=6)

    def test_distance_at_properties(self) -> None:
        """distance_at starts at 0, ends at d, is monotone, and is symmetric at T/2."""
        for dist in (1.0, 7.0):
            v, a = 0.8, 0.3
            total = travel_time_s(dist, v, a)
            self.assertAlmostEqual(distance_at(0.0, dist, v, a), 0.0, places=9)
            self.assertAlmostEqual(distance_at(total, dist, v, a), dist, places=9)
            self.assertAlmostEqual(distance_at(total / 2.0, dist, v, a), dist / 2.0, places=6)

            prev = -1.0
            for i in range(51):
                t = total * i / 50.0
                pos = distance_at(t, dist, v, a)
                self.assertGreaterEqual(pos + 1e-12, prev)
                prev = pos

    def test_boarding_time_from_z(self) -> None:
        spec_fixed = BoardingTimeSpec(mean=1.2, std=0.0, min=0.3)
        self.assertAlmostEqual(boarding_time_from_z(spec_fixed, -5.0), 1.2)
        self.assertAlmostEqual(boarding_time_from_z(spec_fixed, 3.0), 1.2)

        spec_var = BoardingTimeSpec(mean=1.2, std=0.5, min=0.3)
        self.assertAlmostEqual(boarding_time_from_z(spec_var, -10.0), 0.3)
        self.assertAlmostEqual(boarding_time_from_z(spec_var, 2.0), 2.2)


if __name__ == "__main__":
    unittest.main()
