"""Local HTTP server for the Smart Elevator Web GUI (REQ-10, UC-04, UC-05, SDD §5)."""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from src.algorithms import ALGORITHMS, ESP32CommunicationError, ESP32HttpAllocator, create_allocator
from src.generator import PATTERNS, generate_requests
from src.models import ContractValidationError, SimulationConfig, load_config, validate_config
from src.simulator import Simulator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIGS_DIR = PROJECT_ROOT / "configs"
STATIC_DIR = Path(__file__).resolve().parent / "static"


def list_config_files() -> list[str]:
    """Return sorted *.config.json filenames from configs/."""
    if not CONFIGS_DIR.exists():
        return []
    return sorted(p.name for p in CONFIGS_DIR.glob("*.config.json"))


def _resolve_config(
    config_name: str,
    seed_override: int | None,
    num_elevators: int | None = None,
) -> SimulationConfig:
    safe_name = Path(config_name).name
    cfg_path = CONFIGS_DIR / safe_name
    if not cfg_path.is_file():
        raise FileNotFoundError(f"Config file '{safe_name}' not found in configs/.")
    cfg = load_config(cfg_path)
    raw = cfg.to_dict()
    changed = False

    if seed_override is not None:
        raw["seed"] = int(seed_override)
        changed = True

    if num_elevators is not None:
        target = max(1, min(12, int(num_elevators)))
        existing = list(raw["building"]["elevators"])
        b_floors = raw["building"]["floors"]
        all_floors = list(cfg.building.floors.floors)

        if target <= len(existing):
            chosen = existing[:target]
            # Guarantee at least one elevator serves all building floors so Rule 6 always holds.
            chosen[0] = {**chosen[0], "floors": b_floors}
            if chosen[0]["initial_floor"] not in all_floors:
                chosen[0]["initial_floor"] = all_floors[0]
        else:
            chosen = list(existing)
            template = {**existing[0], "floors": b_floors}
            used_ids = {e["id"] for e in chosen}
            next_num = len(chosen) + 1
            while len(chosen) < target:
                eid = f"E{next_num}"
                while eid in used_ids:
                    next_num += 1
                    eid = f"E{next_num}"
                used_ids.add(eid)
                # Stagger initial floor cleanly across the building
                idx = int(((len(chosen)) * (len(all_floors) - 1)) / max(1, target - 1))
                chosen.append(
                    {
                        **template,
                        "id": eid,
                        "initial_floor": all_floors[idx],
                    }
                )
                next_num += 1

        raw["building"]["elevators"] = chosen
        changed = True

    return validate_config(raw) if changed else cfg


def _simulate_with_frames(
    config: SimulationConfig,
    requests_list: list,
    algo_name: str,
    esp32_url: str | None = None,
    esp32_token: str | None = None,
    esp32_timeout: float = 1.0,
) -> dict[str, Any]:
    """Run one simulation and capture keyframes for smooth browser playback."""
    if algo_name == "esp32":
        allocator = create_allocator(
            "esp32",
            base_url=esp32_url or "http://192.168.4.1",
            api_token=esp32_token or None,
            timeout_s=esp32_timeout,
        )
    else:
        allocator = create_allocator(algo_name)

    frames: list[dict[str, Any]] = []

    def capture(sim: Simulator) -> None:
        waiting_by_floor: dict[int, int] = {}
        for elev in sim.elevators:
            for p in elev.waiting:
                waiting_by_floor[p.src] = waiting_by_floor.get(p.src, 0) + 1
        completed = sum(1 for p in sim.passengers if p.dropoff_time_s is not None)
        rereqs = sum(p.rerequests for p in sim.passengers)
        frames.append(
            {
                "t": round(sim.clock, 3),
                "completed": completed,
                "rerequests": rereqs,
                "waiting": waiting_by_floor,
                "elevators": [
                    {
                        "id": e.spec.id,
                        "pos": round(e.position(sim.clock), 3),
                        "phase": e.phase.value,
                        "dir": e.direction,
                        "persons": e.persons,
                        "load_kg": round(e.load_kg, 1),
                        "queue": e.planned_queue()[:6],
                    }
                    for e in sim.elevators
                ],
            }
        )

    sim = Simulator(config, allocator)
    # Initial t=0 frame before any requests
    capture(sim)
    try:
        result = sim.run(requests_list, speed_multiplier=0.0, on_step=capture)
    finally:
        if isinstance(allocator, ESP32HttpAllocator):
            allocator.close()

    # Compact recent events for live feed & CSV export
    events_out = [
        {
            "request_id": ev.request_id,
            "time_s": round(ev.time_s, 2),
            "src": ev.src,
            "dst": ev.dst,
            "elevator_id": ev.elevator_id,
            "event": ev.event,
            "floor": ev.floor,
        }
        for ev in result.events
    ]

    return {
        "algorithm": result.algorithm,
        "metrics": result.metrics,
        "duration_s": frames[-1]["t"] if frames else 0.0,
        "frames": frames,
        "events": events_out,
    }


def run_simulation_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate API parameters and run 1 or 2 algorithms on identical requests."""
    config_name = str(payload.get("config", "tower.config.json"))
    num_requests = max(1, min(1000, int(payload.get("num_requests", 80))))
    duration_s = max(10.0, min(7200.0, float(payload.get("duration_s", 300.0))))
    pattern = str(payload.get("pattern", "up_peak"))
    seed_raw = payload.get("seed")
    seed_override = int(seed_raw) if seed_raw not in (None, "") else None
    elev_raw = payload.get("num_elevators")
    num_elevators = int(elev_raw) if elev_raw not in (None, "") else None

    algo_left = str(payload.get("algo_left", "smart"))
    algo_right = payload.get("algo_right")
    raw_algos = payload.get("algos")
    if isinstance(raw_algos, list) and raw_algos:
        algos = [str(a) for a in raw_algos[:3] if str(a) not in ("", "none")]
    else:
        algos = [algo_left]
        if algo_right not in ("", "none", None):
            algos.append(str(algo_right))

    esp32_url = payload.get("esp32_url")
    esp32_token = payload.get("esp32_token")

    config = _resolve_config(config_name, seed_override, num_elevators=num_elevators)
    reqs = generate_requests(
        config,
        num_requests=num_requests,
        duration_s=duration_s,
        pattern=pattern,
        seed=config.seed,
    )

    building = config.building
    lobby = (
        building.metadata.lobby_floor
        if building.metadata and building.metadata.lobby_floor is not None
        else (0 if 0 in building.floors else building.floors.min_floor)
    )
    building_type = (
        building.metadata.building_type
        if building.metadata and building.metadata.building_type is not None
        else "mixed"
    )
    building_info = {
        "name": building.name,
        "building_type": building_type,
        "min_floor": building.floors.min_floor,
        "max_floor": building.floors.max_floor,
        "floors": list(building.floors.floors),
        "lobby_floor": lobby,
        "elevators": [
            {
                "id": e.id,
                "floors": list(e.floors.floors),
                "initial_floor": e.initial_floor,
                "max_persons": e.max_persons,
                "max_weight_kg": e.max_weight_kg,
            }
            for e in building.elevators
        ],
    }

    runs = [
        _simulate_with_frames(
            config,
            reqs,
            algo_name,
            esp32_url=esp32_url,
            esp32_token=esp32_token,
        )
        for algo_name in algos
    ]

    return {
        "config": config_name,
        "seed": config.seed,
        "pattern": pattern,
        "num_requests": len(reqs),
        "building": building_info,
        "runs": runs,
    }


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer serving the Web GUI and simulation API."""

    class _GuiHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_static(self, rel_path: str) -> None:
            target = (STATIC_DIR / rel_path).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self._send_json(404, {"error": "Static asset not found."})
                return
            content_type, _ = mimetypes.guess_type(str(target))
            raw = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{content_type or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                self._send_static("index.html")
                return
            if path.startswith("/static/"):
                self._send_static(path[len("/static/") :])
                return
            if path == "/api/meta":
                self._send_json(
                    200,
                    {
                        "configs": list_config_files(),
                        "patterns": list(PATTERNS),
                        "algorithms": list(ALGORITHMS.keys()),
                    },
                )
                return
            if path == "/api/esp32/health":
                qs = parse_qs(parsed.query)
                url = (qs.get("url") or ["http://192.168.4.1"])[0]
                token = (qs.get("token") or [""])[0] or None
                alloc = ESP32HttpAllocator(base_url=url, api_token=token, timeout_s=1.0, max_retries=0)
                try:
                    info = alloc.health()
                    self._send_json(200, {"online": True, "url": url, "health": info})
                except ESP32CommunicationError as exc:
                    self._send_json(200, {"online": False, "url": url, "error": str(exc)})
                finally:
                    alloc.close()
                return

            self._send_json(404, {"error": f"Unknown endpoint '{path}'."})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/api/simulate":
                self._send_json(404, {"error": f"Unknown endpoint '{parsed.path}'."})
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else {}
            except ValueError as exc:
                self._send_json(400, {"error": f"Invalid JSON body: {exc}"})
                return

            try:
                result = run_simulation_payload(payload)
            except (FileNotFoundError, ValueError, ContractValidationError) as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except ESP32CommunicationError as exc:
                self._send_json(502, {"error": str(exc)})
                return
            except Exception as exc:  # pragma: no cover
                self._send_json(500, {"error": f"Simulation error: {exc}"})
                return

            self._send_json(200, result)

    return ThreadingHTTPServer((host, port), _GuiHandler)
