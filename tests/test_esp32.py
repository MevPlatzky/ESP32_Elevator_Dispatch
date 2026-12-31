"""Integration tests for ESP32HttpAllocator and the ESP32 firmware service (TC-09, TC-10)."""

from __future__ import annotations

import json
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import requests

from src.algorithms import (
    ESP32CommunicationError,
    ESP32HttpAllocator,
    SmartCostAllocator,
    create_allocator,
)
from src.generator import generate_requests
from src.models import ElevatorState, Request, load_config
from src.simulator import Simulator

# Import the exact MicroPython-compatible service module that runs on ESP32-S3-Zero.
FIRMWARE_DIR = Path(__file__).resolve().parents[1] / "esp32" / "firmware"
if str(FIRMWARE_DIR) not in sys.path:
    sys.path.insert(0, str(FIRMWARE_DIR))

from allocator_service import ElevatorAllocatorService  # noqa: E402

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "example.config.json"


class _MockESP32Server:
    """In-process HTTP+JSON server wrapping the real ESP32 ElevatorAllocatorService."""

    def __init__(
        self,
        api_token: str = "",
        fail_first_allocate: int = 0,
        delay_s: float = 0.0,
    ) -> None:
        self.service = ElevatorAllocatorService()
        self.api_token = api_token
        self.fail_first_allocate = fail_first_allocate
        self.delay_s = delay_s
        self._allocate_calls = 0

        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

            def _send(self, code: int, payload: dict) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _authorized(self) -> bool:
                if not parent.api_token:
                    return True
                return self.headers.get("Authorization", "") == f"Bearer {parent.api_token}"

            def do_GET(self) -> None:  # noqa: N802
                if not self._authorized():
                    self._send(401, {"error": "Unauthorized"})
                    return
                if self.path == "/health":
                    code, resp = parent.service.handle_health()
                    self._send(code, resp)
                else:
                    self._send(404, {"error": "Not found"})

            def do_POST(self) -> None:  # noqa: N802
                if not self._authorized():
                    self._send(401, {"error": "Unauthorized"})
                    return
                if parent.delay_s > 0:
                    time.sleep(parent.delay_s)

                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                try:
                    payload = json.loads(raw.decode("utf-8"))
                except ValueError:
                    self._send(400, {"error": "Invalid JSON"})
                    return

                if self.path == "/config":
                    code, resp = parent.service.handle_config(payload)
                    self._send(code, resp)
                elif self.path == "/allocate":
                    parent._allocate_calls += 1
                    if parent._allocate_calls <= parent.fail_first_allocate:
                        self._send(503, {"error": "Transient error"})
                        return
                    code, resp = parent.service.handle_allocate(payload)
                    self._send(code, resp)
                else:
                    self._send(404, {"error": "Not found"})

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.base_url = f"http://127.0.0.1:{self._httpd.server_port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def __enter__(self) -> _MockESP32Server:
        self._thread.start()
        return self

    def __exit__(self, *args) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=2.0)


class TestESP32Integration(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config(EXAMPLE_CONFIG_PATH)

    def test_health_config_and_full_simulation_parity_tc09(self) -> None:
        """TC-09: ESP32HttpAllocator produces 100% identical results to local SmartCostAllocator."""
        reqs = generate_requests(self.config, 40, 300.0)
        local_result = Simulator(self.config, SmartCostAllocator()).run(reqs)

        with _MockESP32Server() as srv:
            alloc = create_allocator("esp32", base_url=srv.base_url, timeout_s=1.0)
            assert isinstance(alloc, ESP32HttpAllocator)
            try:
                health_before = alloc.health()
                self.assertEqual(health_before, {"status": "ok", "elevators_loaded": 0})

                esp_result = Simulator(self.config, alloc).run(reqs)

                health_after = alloc.health()
                self.assertEqual(health_after, {"status": "ok", "elevators_loaded": 2})
            finally:
                alloc.close()

        self.assertEqual(esp_result.events, local_result.events)
        self.assertEqual(esp_result.metrics, local_result.metrics)

    def test_bearer_token_authentication_tc10(self) -> None:
        """TC-10: Missing/wrong Bearer token returns 401; valid token succeeds with 200 OK."""
        with _MockESP32Server(api_token="secret-ex3-token") as srv:
            unauth = ESP32HttpAllocator(base_url=srv.base_url, api_token=None)
            wrong = ESP32HttpAllocator(base_url=srv.base_url, api_token="wrong-token")
            valid = ESP32HttpAllocator(base_url=srv.base_url, api_token="secret-ex3-token")
            try:
                with self.assertRaises(ESP32CommunicationError) as ctx1:
                    unauth.health()
                self.assertIn("401", str(ctx1.exception))

                with self.assertRaises(ESP32CommunicationError) as ctx2:
                    wrong.initialize(self.config)
                self.assertIn("401", str(ctx2.exception))

                self.assertEqual(valid.health()["status"], "ok")
                valid.initialize(self.config)
                resp = valid.allocate(
                    Request("R1", 1.0, 0, 7),
                    [ElevatorState("E1", 1.0, 0, []), ElevatorState("E2", 1.0, 10, [])],
                )
                self.assertEqual(resp.request_id, "R1")
                self.assertEqual(resp.elevator_id, "E1")
            finally:
                unauth.close()
                wrong.close()
                valid.close()

    def test_api_error_status_codes(self) -> None:
        """Verify 409 (unconfigured), 400 (src==dst), and 422 (no eligible elevator)."""
        with _MockESP32Server() as srv:
            # 409 before /config
            r409 = requests.post(
                f"{srv.base_url}/allocate",
                json={"request": {"request_id": "R1", "time_s": 0.0, "src": 0, "dst": 5}, "states": []},
                timeout=1.0,
            )
            self.assertEqual(r409.status_code, 409)

            # Configure
            r_cfg = requests.post(
                f"{srv.base_url}/config",
                json=self.config.to_dict(),
                timeout=1.0,
            )
            self.assertEqual(r_cfg.status_code, 200)

            # 400 when src == dst
            r400 = requests.post(
                f"{srv.base_url}/allocate",
                json={"request": {"request_id": "R1", "time_s": 0.0, "src": 5, "dst": 5}, "states": []},
                timeout=1.0,
            )
            self.assertEqual(r400.status_code, 400)

            # 422 when no elevator serves floor 99
            r422 = requests.post(
                f"{srv.base_url}/allocate",
                json={
                    "request": {"request_id": "R1", "time_s": 0.0, "src": 0, "dst": 99},
                    "states": [
                        {"elevator_id": "E1", "time_s": 0.0, "floor": 0, "queue": []},
                        {"elevator_id": "E2", "time_s": 0.0, "floor": 10, "queue": []},
                    ],
                },
                timeout=1.0,
            )
            self.assertEqual(r422.status_code, 422)

    def test_retries_on_transient_503_and_timeout(self) -> None:
        """Client retries transient 5xx up to max_retries and raises on timeout."""
        with _MockESP32Server(fail_first_allocate=2) as srv:
            alloc = ESP32HttpAllocator(base_url=srv.base_url, timeout_s=1.0, max_retries=2)
            try:
                alloc.initialize(self.config)
                resp = alloc.allocate(
                    Request("R1", 1.0, 0, 7),
                    [ElevatorState("E1", 1.0, 0, []), ElevatorState("E2", 1.0, 10, [])],
                )
                self.assertEqual(resp.elevator_id, "E1")
            finally:
                alloc.close()

        with _MockESP32Server(delay_s=0.3) as slow_srv:
            alloc = ESP32HttpAllocator(base_url=slow_srv.base_url, timeout_s=0.05, max_retries=0)
            try:
                alloc.config = self.config
                with self.assertRaises(ESP32CommunicationError):
                    alloc.allocate(
                        Request("R1", 1.0, 0, 7),
                        [ElevatorState("E1", 1.0, 0, []), ElevatorState("E2", 1.0, 10, [])],
                    )
            finally:
                alloc.close()


if __name__ == "__main__":
    unittest.main()
