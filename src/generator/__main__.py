"""CLI entry point: python -m src.generator [options]."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.models import load_config, write_requests_csv

from .request_generator import PATTERNS, RequestGenerator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a deterministic requests.csv file from a SimulationConfig JSON."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("configs/example.config.json"),
        help="Path to the SimulationConfig JSON file (default: configs/example.config.json).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/requests.csv"),
        help="Output CSV path (default: data/requests.csv).",
    )
    parser.add_argument(
        "--num",
        type=int,
        default=100,
        help="Number of requests to generate (default: 100).",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=600.0,
        help="Time window duration in seconds (default: 600).",
    )
    parser.add_argument(
        "--pattern",
        choices=PATTERNS,
        default="auto",
        help="Traffic pattern (default: auto).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional random seed override (defaults to config.seed).",
    )
    args = parser.parse_args(argv)

    config = load_config(args.config)
    generator = RequestGenerator(config, seed=args.seed)
    resolved_pattern = generator.resolve_pattern(args.pattern)
    requests = generator.generate(
        num_requests=args.num,
        duration_s=args.duration,
        pattern=args.pattern,
    )
    write_requests_csv(requests, args.out)

    lobby_count = sum(
        1 for r in requests if r.src == generator.lobby or r.dst == generator.lobby
    )
    lobby_pct = 100.0 * lobby_count / len(requests)
    print(
        f"Generated {len(requests)} requests | seed={generator.seed} | "
        f"pattern={resolved_pattern} | lobby_share={lobby_pct:.1f}% | out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
