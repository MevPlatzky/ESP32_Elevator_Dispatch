"""Integration tests for the local Web GUI server and API (REQ-10, UC-04, UC-05)."""

from __future__ import annotations

import threading
import unittest

import requests

from src.gui import create_server


class TestWebGuiServer(unittest.TestCase):
    def setUp(self) -> None:
        self._server = create_server(host="127.0.0.1", port=0)
        self.base_url = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def tearDown(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)

    def test_index_and_static_assets_served(self) -> None:
        r_idx = requests.get(f"{self.base_url}/", timeout=2.0)
        self.assertEqual(r_idx.status_code, 200)
        self.assertIn("SMART ELEVATOR", r_idx.text)

        r_css = requests.get(f"{self.base_url}/static/styles.css", timeout=2.0)
        self.assertEqual(r_css.status_code, 200)

        r_js = requests.get(f"{self.base_url}/static/app.js", timeout=2.0)
        self.assertEqual(r_js.status_code, 200)

    def test_meta_endpoint_lists_configs_patterns_algorithms(self) -> None:
        r = requests.get(f"{self.base_url}/api/meta", timeout=2.0)
        self.assertEqual(r.status_code, 200)
        meta = r.json()
        for expected in (
            "example.config.json",
            "tower.config.json",
            "residential.config.json",
            "hospital.config.json",
        ):
            self.assertIn(expected, meta["configs"])
        self.assertIn("smart", meta["algorithms"])
        self.assertIn("esp32", meta["algorithms"])
        self.assertIn("up_peak", meta["patterns"])

    def test_simulate_three_tower_race_and_new_buildings(self) -> None:
        for cfg_name in ("residential.config.json", "hospital.config.json"):
            payload = {
                "config": cfg_name,
                "num_requests": 20,
                "duration_s": 200,
                "pattern": "mixed",
                "seed": 42,
                "algos": ["nearest", "round_robin", "smart"],
            }
            r = requests.post(f"{self.base_url}/api/simulate", json=payload, timeout=5.0)
            self.assertEqual(r.status_code, 200, r.text)
            data = r.json()
            self.assertEqual([run["algorithm"] for run in data["runs"]], ["nearest", "round_robin", "smart"])
            self.assertEqual(data["runs"][2]["metrics"]["num_completed"], 20.0)

    def test_simulate_custom_elevator_count(self) -> None:
        payload = {
            "config": "example.config.json",
            "num_requests": 20,
            "duration_s": 200,
            "pattern": "up_peak",
            "seed": 42,
            "num_elevators": 6,
            "algos": ["smart"],
        }
        r = requests.post(f"{self.base_url}/api/simulate", json=payload, timeout=5.0)
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertEqual(len(data["building"]["elevators"]), 6)
        self.assertEqual(data["runs"][0]["metrics"]["num_completed"], 20.0)

    def test_simulate_side_by_side_smart_vs_nearest(self) -> None:
        payload = {
            "config": "example.config.json",
            "num_requests": 30,
            "duration_s": 200,
            "pattern": "up_peak",
            "seed": 42,
            "algo_left": "smart",
            "algo_right": "nearest",
        }
        r = requests.post(f"{self.base_url}/api/simulate", json=payload, timeout=5.0)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data["runs"]), 2)
        self.assertEqual(data["runs"][0]["algorithm"], "smart")
        self.assertEqual(data["runs"][1]["algorithm"], "nearest")
        self.assertEqual(data["runs"][0]["metrics"]["num_completed"], 30.0)
        self.assertGreater(len(data["runs"][0]["frames"]), 10)
        self.assertEqual(len(data["building"]["elevators"]), 2)

    def test_simulate_rejects_unknown_config(self) -> None:
        r = requests.post(
            f"{self.base_url}/api/simulate",
            json={"config": "does_not_exist.json"},
            timeout=2.0,
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("error", r.json())


if __name__ == "__main__":
    unittest.main()
