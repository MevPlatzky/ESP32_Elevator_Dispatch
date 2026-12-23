"""Unit tests for the deterministic request generator (Stage 2)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.generator import PATTERNS, RequestGenerator, generate_requests
from src.models import (
    load_config,
    read_requests_csv,
    validate_requests,
    write_requests_csv,
)

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "example.config.json"


class TestRequestGenerator(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config(EXAMPLE_CONFIG_PATH)

    def test_determinism_and_different_seed(self) -> None:
        """TC-04: Same seed produces identical output; different seed differs."""
        gen = RequestGenerator(self.config)
        run_a = gen.generate(50, 300.0, pattern="auto")
        run_b = gen.generate(50, 300.0, pattern="auto")
        run_c = RequestGenerator(self.config).generate(50, 300.0, pattern="auto")
        self.assertEqual(run_a, run_b)
        self.assertEqual(run_a, run_c)

        run_other = RequestGenerator(self.config, seed=43).generate(50, 300.0, pattern="auto")
        self.assertNotEqual(run_a, run_other)

    def test_validity_and_sorting(self) -> None:
        """Generated requests pass full contract validation and are sorted with unique IDs."""
        requests = generate_requests(self.config, 100, 600.0, pattern="auto")
        validate_requests(requests, self.config)
        self.assertEqual(len(requests), 100)
        self.assertEqual(len({r.request_id for r in requests}), 100)
        for r in requests:
            self.assertGreaterEqual(r.time_s, 0.0)
            self.assertLessEqual(r.time_s, 600.0)
            self.assertNotEqual(r.src, r.dst)
            self.assertTrue(self.config.building.eligible_elevators(r.src, r.dst))
        keys = [(r.time_s, r.request_id) for r in requests]
        self.assertEqual(keys, sorted(keys))

    def test_all_patterns_valid_on_example_with_express_elevator(self) -> None:
        """Every generated pair across all patterns is valid even when E2 skips floors 1-9."""
        gen = RequestGenerator(self.config)
        for pattern in PATTERNS:
            with self.subTest(pattern=pattern):
                reqs = gen.generate(500, 1200.0, pattern=pattern)
                validate_requests(reqs, self.config)
                self.assertEqual(len(reqs), 500)

    def test_up_peak_and_down_peak_shares(self) -> None:
        """up_peak sends >= 70% from lobby; down_peak sends >= 70% to lobby."""
        gen = RequestGenerator(self.config)
        up = gen.generate(400, 600.0, pattern="up_peak")
        up_from_lobby = sum(1 for r in up if r.src == gen.lobby)
        self.assertGreaterEqual(up_from_lobby / len(up), 0.70)

        down = gen.generate(400, 600.0, pattern="down_peak")
        down_to_lobby = sum(1 for r in down if r.dst == gen.lobby)
        self.assertGreaterEqual(down_to_lobby / len(down), 0.70)

    def test_auto_pattern_and_seed_override(self) -> None:
        """'auto' maps office -> up_peak; explicit seed overrides config.seed."""
        gen_default = RequestGenerator(self.config)
        self.assertEqual(gen_default.resolve_pattern("auto"), "up_peak")
        self.assertEqual(gen_default.seed, self.config.seed)

        gen_override = RequestGenerator(self.config, seed=7)
        self.assertEqual(gen_override.seed, 7)

    def test_csv_round_trip_exact_match(self) -> None:
        """Writing to CSV and reading back matches the in-memory list exactly."""
        requests = generate_requests(self.config, 80, 500.0, pattern="mixed")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "requests.csv"
            write_requests_csv(requests, path)
            loaded = read_requests_csv(path, self.config)
            self.assertEqual(loaded, requests)

    def test_invalid_arguments_raise_value_error(self) -> None:
        gen = RequestGenerator(self.config)
        with self.assertRaises(ValueError):
            gen.generate(0, 100.0)
        with self.assertRaises(ValueError):
            gen.generate(10, 0.0)
        with self.assertRaises(ValueError):
            gen.generate(10, 100.0, pattern="bogus")

    def test_many_time_ties_keep_valid_sort_order(self) -> None:
        """Zero-padded IDs preserve (time_s, request_id) ordering under heavy ties."""
        requests = generate_requests(self.config, 300, 1.0, pattern="uniform")
        validate_requests(requests, self.config)
        self.assertEqual(requests[0].request_id, "R00001")
        self.assertEqual(requests[-1].request_id, "R00300")


if __name__ == "__main__":
    unittest.main()
