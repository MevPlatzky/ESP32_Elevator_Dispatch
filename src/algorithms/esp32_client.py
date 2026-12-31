"""HTTP+JSON Allocator client connecting the PC simulator to an ESP32 server (docs/05_API.md)."""

from __future__ import annotations

import os
from typing import Any

import requests

from src.models import ElevatorState, Request, Response, SimulationConfig

from .base import Allocator


class ESP32CommunicationError(RuntimeError):
    """Raised when the ESP32 HTTP allocator is unreachable or returns an error."""


class ESP32HttpAllocator(Allocator):
    """Online allocator delegating decisions to an ESP32 HTTP/HTTPS + JSON server."""

    name: str = "esp32"

    def __init__(
        self,
        base_url: str | None = None,
        api_token: str | None = None,
        timeout_s: float = 0.5,
        max_retries: int = 2,
        verify_tls: bool = True,
        session: requests.Session | None = None,
    ) -> None:
        super().__init__()
        raw_url = base_url if base_url is not None else os.environ.get("ESP32_URL", "http://192.168.1.100")
        self.base_url = raw_url.rstrip("/")
        self.api_token = api_token if api_token is not None else os.environ.get("ESP32_API_TOKEN")
        self.timeout_s = float(timeout_s)
        self.max_retries = int(max_retries)
        self.verify_tls = verify_tls
        self._session = session if session is not None else requests.Session()
        self._owns_session = session is None

    def close(self) -> None:
        """Close the underlying HTTP session if owned by this allocator."""
        if self._owns_session:
            self._session.close()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"
        return headers

    def _request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        req_timeout = self.timeout_s if timeout_s is None else timeout_s
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                resp = self._session.request(
                    method=method,
                    url=url,
                    json=payload,
                    headers=self._headers(),
                    timeout=req_timeout,
                    verify=self.verify_tls,
                )
            except requests.RequestException as exc:
                last_error = exc
                if attempt < self.max_retries:
                    continue
                raise ESP32CommunicationError(
                    f"ESP32 {method} {url} failed after {attempt + 1} attempt(s): {exc}"
                ) from exc

            if resp.status_code == 200:
                try:
                    data = resp.json()
                except ValueError as exc:
                    raise ESP32CommunicationError(
                        f"ESP32 {method} {url} returned invalid JSON: {exc}"
                    ) from exc
                if not isinstance(data, dict):
                    raise ESP32CommunicationError(
                        f"ESP32 {method} {url} returned non-object JSON: {type(data).__name__}"
                    )
                return data

            # Retry only on transient 5xx server errors; surface 4xx errors immediately.
            if 500 <= resp.status_code < 600 and attempt < self.max_retries:
                last_error = ESP32CommunicationError(
                    f"ESP32 {method} {url} returned HTTP {resp.status_code}: {resp.text}"
                )
                continue

            raise ESP32CommunicationError(
                f"ESP32 {method} {url} returned HTTP {resp.status_code}: {resp.text}"
            )

        raise ESP32CommunicationError(
            f"ESP32 {method} {url} failed: {last_error}"
        )

    def health(self) -> dict[str, Any]:
        """Call GET /health to verify ESP32 readiness."""
        return self._request_json("GET", "/health")

    def initialize(self, config: SimulationConfig) -> None:
        """Send POST /config once before online requests begin."""
        super().initialize(config)
        # Config payload can be larger than a single request, so allow at least 2s on init.
        init_timeout = max(self.timeout_s, 2.0)
        self._request_json("POST", "/config", payload=config.to_dict(), timeout_s=init_timeout)

    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        """Send POST /allocate with the incoming Request and current ElevatorStates."""
        if self.config is None:
            raise RuntimeError("ESP32HttpAllocator must be initialized with a SimulationConfig first.")

        payload = {
            "request": request.to_dict(),
            "states": [st.to_dict() for st in states],
        }
        data = self._request_json("POST", "/allocate", payload=payload)

        if "request_id" not in data or "elevator_id" not in data:
            raise ESP32CommunicationError(
                f"ESP32 /allocate response missing required keys: {data}"
            )
        return Response(
            request_id=str(data["request_id"]),
            elevator_id=str(data["elevator_id"]),
        )
