"""CLI entry point: python -m src.simulator [options]."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.algorithms import ALGORITHMS, create_allocator
from src.models import load_config, read_requests_csv, write_output_csv

from .engine import Simulator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a headless smart elevator simulation and write output.csv."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("configs/example.config.json"),
        help="Path to SimulationConfig JSON (default: configs/example.config.json).",
    )
    parser.add_argument(
        "--requests",
        type=Path,
        default=Path("data/example_requests.csv"),
        help="Path to requests.csv (default: data/example_requests.csv).",
    )
    parser.add_argument(
        "--algo",
        choices=tuple(ALGORITHMS.keys()),
        default="nearest",
        help="Allocation algorithm name (default: nearest).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/output.csv"),
        help="Output CSV path (default: data/output.csv).",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=0.0,
        help="Virtual time speed multiplier (0 = instant, default: 0).",
    )
    parser.add_argument(
        "--esp32-url",
        type=str,
        default=None,
        help="ESP32 base URL when --algo esp32 (e.g. http://192.168.1.42).",
    )
    parser.add_argument(
        "--esp32-token",
        type=str,
        default=None,
        help="Optional Bearer API token for ESP32 authentication.",
    )
    parser.add_argument(
        "--esp32-timeout",
        type=float,
        default=0.5,
        help="HTTP timeout in seconds for ESP32 requests (default: 0.5).",
    )
    args = parser.parse_args(argv)

    config = load_config(args.config)
    requests = read_requests_csv(args.requests, config)
    if args.algo == "esp32":
        allocator = create_allocator(
            "esp32",
            base_url=args.esp32_url,
            api_token=args.esp32_token,
            timeout_s=args.esp32_timeout,
        )
    else:
        allocator = create_allocator(args.algo)
    sim = Simulator(config, allocator)
    result = sim.run(requests, speed_multiplier=args.speed)
    write_output_csv(result.events, args.out)

    m = result.metrics
    print(
        f"algo={result.algorithm} | requests={int(m['num_passengers'])} | "
        f"completed={int(m['num_completed'])} | rerequests={int(m['num_rerequests'])} | "
        f"avg_wait={m['avg_wait_s']:.2f}s | avg_travel={m['avg_travel_s']:.2f}s | "
        f"avg_total={m['avg_total_s']:.2f}s | out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
