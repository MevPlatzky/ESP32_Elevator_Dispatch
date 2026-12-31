"""Unit tests for data models, contract schema validation, Section 13 rules, and CSV I/O."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from src.models import (
    ContractValidationError,
    ElevatorState,
    OutputEvent,
    Request,
    Response,
    load_config,
    read_output_csv,
    read_requests_csv,
    validate_config,
    validate_elevator_state,
    validate_request,
    validate_requests,
    validate_response,
    write_output_csv,
    write_requests_csv,
)

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "example.config.json"


def _load_example_raw() -> dict:
    with EXAMPLE_CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


class TestConfigValidation(unittest.TestCase):
    def test_valid_example_config_and_round_trip(self) -> None:
        """TC-01: example.config.json validates cleanly and round-trips through to_dict()."""
        cfg = load_config(EXAMPLE_CONFIG_PATH)
        self.assertEqual(cfg.seed, 42)
        self.assertEqual(cfg.building.name, "Ariel Tower")
        self.assertEqual(len(cfg.building.elevators), 2)
        self.assertEqual(cfg.building.floors.min_floor, -2)
        self.assertEqual(cfg.building.floors.max_floor, 20)

        re_validated = validate_config(cfg.to_dict())
        self.assertEqual(re_validated.to_dict(), cfg.to_dict())

    def test_reject_extra_key_at_root(self) -> None:
        """TC-02: Unknown keys are rejected at root level."""
        raw = _load_example_raw()
        raw["extra_key"] = True
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_reject_extra_key_at_building(self) -> None:
        """TC-02: Unknown keys are rejected at building level."""
        raw = _load_example_raw()
        raw["building"]["unexpected"] = 123
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_reject_extra_key_at_metadata(self) -> None:
        """TC-02: Unknown keys are rejected at metadata level."""
        raw = _load_example_raw()
        raw["building"]["metadata"]["owner"] = "ACME"
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_reject_extra_key_at_elevator(self) -> None:
        """TC-02: Unknown keys are rejected at elevator level."""
        raw = _load_example_raw()
        raw["building"]["elevators"][0]["brand"] = "Schindler"
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_reject_extra_key_at_boarding_time(self) -> None:
        """TC-02: Unknown keys are rejected at boarding_time_s level."""
        raw = _load_example_raw()
        raw["building"]["elevators"][0]["boarding_time_s"]["max"] = 5.0
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_rule_1_duplicate_elevator_ids(self) -> None:
        """TC-03 / Rule 1: Elevator IDs must be unique."""
        raw = _load_example_raw()
        raw["building"]["elevators"][1]["id"] = "E1"
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_rule_2_elevator_floor_outside_building(self) -> None:
        """TC-03 / Rule 2: Elevator floors must be a subset of building floors."""
        raw = _load_example_raw()
        raw["building"]["elevators"][1]["floors"].append(25)
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_rule_3_initial_floor_not_in_elevator_floors(self) -> None:
        """TC-03 / Rule 3: initial_floor must be in the elevator's own floors."""
        raw = _load_example_raw()
        raw["building"]["elevators"][1]["initial_floor"] = 3
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_rule_4_range_max_less_than_min(self) -> None:
        """TC-03 / Rule 4: Floors range must satisfy max >= min."""
        raw = _load_example_raw()
        raw["building"]["floors"] = {"min": 10, "max": 5}
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_rule_5_boarding_min_greater_than_mean(self) -> None:
        """TC-03 / Rule 5: boarding_time_s.min must be <= mean."""
        raw = _load_example_raw()
        raw["building"]["elevators"][0]["boarding_time_s"]["min"] = 2.0
        with self.assertRaises(ContractValidationError):
            validate_config(raw)

    def test_rule_7_lobby_floor_not_in_building(self) -> None:
        """TC-03 / Rule 7: lobby_floor must be in building floors."""
        raw = _load_example_raw()
        raw["building"]["metadata"]["lobby_floor"] = 99
        with self.assertRaises(ContractValidationError):
            validate_config(raw)


class TestMessagesAndRules(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config(EXAMPLE_CONFIG_PATH)

    def test_valid_request_and_response(self) -> None:
        req = validate_request(Request("R1", 3.1, 0, 7), self.config)
        resp = validate_response(Response("R1", "E1"), req, self.config)
        self.assertEqual(resp.elevator_id, "E1")

    def test_rule_6_src_equals_dst(self) -> None:
        """Rule 6: src == dst must be rejected."""
        with self.assertRaises(ContractValidationError):
            validate_request(Request("R1", 1.0, 5, 5), self.config)

    def test_rule_6_no_common_elevator(self) -> None:
        """Rule 6: Floor pair with no serving elevator must be rejected."""
        raw = _load_example_raw()
        raw["building"]["elevators"][0]["floors"] = [0, 1, 2]
        raw["building"]["elevators"][1]["floors"] = [3, 4, 5]
        raw["building"]["elevators"][1]["initial_floor"] = 3
        cfg = validate_config(raw)
        with self.assertRaises(ContractValidationError):
            validate_request(Request("R1", 1.0, 1, 4), cfg)

    def test_validate_requests_sorting_and_duplicates(self) -> None:
        r1 = Request("R1", 1.0, 0, 5)
        r2 = Request("R2", 2.0, 0, 10)
        validate_requests([r1, r2], self.config)

        # Ties on time_s accept any request_id order (e.g. external generators).
        validate_requests(
            [Request("R9", 1.0, 0, 5), Request("R10", 1.0, 0, 6)],
            self.config,
        )

        with self.assertRaises(ContractValidationError):
            validate_requests([r2, r1], self.config)

        with self.assertRaises(ContractValidationError):
            validate_requests([r1, copy.deepcopy(r1)], self.config)

    def test_rule_8_response_wrong_elevator_or_request_id(self) -> None:
        """Rule 8: E2 does not serve floor 7, and request_id must match."""
        req = Request("R1", 3.1, 0, 7)
        with self.assertRaises(ContractValidationError):
            validate_response(Response("R1", "E2"), req, self.config)

        with self.assertRaises(ContractValidationError):
            validate_response(Response("R99", "E1"), req, self.config)

        with self.assertRaises(ContractValidationError):
            validate_response(Response("R1", "NO_SUCH"), req, self.config)

    def test_elevator_state_validation(self) -> None:
        state = ElevatorState(
            elevator_id="E1",
            time_s=5.0,
            floor=2,
            queue=[5, 7],
            persons=2,
            load_kg=150.0,
        )
        validated = validate_elevator_state(state, self.config)
        self.assertEqual(validated.floor, 2)

        bad_floor = ElevatorState(elevator_id="E2", time_s=5.0, floor=3, queue=[])
        with self.assertRaises(ContractValidationError):
            validate_elevator_state(bad_floor, self.config)

        bad_id = ElevatorState(elevator_id="E99", time_s=5.0, floor=0, queue=[])
        with self.assertRaises(ContractValidationError):
            validate_elevator_state(bad_id, self.config)

        bad_queue = ElevatorState(elevator_id="E2", time_s=5.0, floor=10, queue=[12, 3])
        with self.assertRaises(ContractValidationError):
            validate_elevator_state(bad_queue, self.config)


class TestCsvIo(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config(EXAMPLE_CONFIG_PATH)

    def test_requests_csv_round_trip(self) -> None:
        requests = [
            Request("R2", 9.85, 0, 12),
            Request("R1b", 3.10, 0, 8),
            Request("R1a", 3.10, 0, 7),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "requests.csv"
            write_requests_csv(requests, path)
            loaded = read_requests_csv(path, self.config)
            self.assertEqual([r.request_id for r in loaded], ["R1a", "R1b", "R2"])
            self.assertAlmostEqual(loaded[0].time_s, 3.10)
            self.assertAlmostEqual(loaded[1].time_s, 3.10)
            self.assertAlmostEqual(loaded[2].time_s, 9.85)

    def test_output_csv_round_trip(self) -> None:
        events = [
            OutputEvent("R1", 3.10, 0, 7, "E1", "ASSIGN", 0),
            OutputEvent("R1", 5.10, 0, 7, "E1", "PICKUP", 0),
            OutputEvent("R1", 22.22, 0, 7, "E1", "DROPOFF", 7),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "output.csv"
            write_output_csv(events, path)
            loaded = read_output_csv(path)
            self.assertEqual(loaded, events)

    def test_invalid_csv_headers_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            req_path = Path(tmp) / "bad_requests.csv"
            req_path.write_text("id,time,from,to\nR1,1.0,0,5\n", encoding="utf-8")
            with self.assertRaises(ContractValidationError):
                read_requests_csv(req_path, self.config)

            out_path = Path(tmp) / "bad_output.csv"
            out_path.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
            with self.assertRaises(ContractValidationError):
                read_output_csv(out_path)


if __name__ == "__main__":
    unittest.main()
