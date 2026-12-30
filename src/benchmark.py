"""Benchmark harness comparing allocation algorithms across patterns and seeds."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from typing import Sequence

from src.algorithms import create_allocator
from src.generator import generate_requests
from src.models import SimulationConfig, load_config, validate_config
from src.simulator import Simulator

BENCHMARK_COLUMNS = [
    "pattern",
    "seed",
    "algorithm",
    "avg_wait_s",
    "avg_travel_s",
    "avg_total_s",
    "max_total_s",
    "num_rerequests",
    "num_completed",
]


def run_benchmark(
    config: SimulationConfig,
    num: int = 300,
    duration: float = 1800.0,
    seeds: Sequence[int] = (1, 2, 3, 4, 5),
    patterns: Sequence[str] = ("up_peak", "down_peak", "mixed", "uniform"),
    algos: Sequence[str] = ("nearest", "round_robin", "smart"),
) -> list[dict]:
    """Run every algorithm over every (pattern, seed) scenario and return metric rows."""
    base_dict = config.to_dict()
    rows: list[dict] = []

    for pattern in patterns:
        for seed in seeds:
            seeded_dict = {**base_dict, "seed": int(seed)}
            seeded_cfg = validate_config(seeded_dict)
            requests = generate_requests(seeded_cfg, num, duration, pattern=pattern, seed=seed)
            for algo_name in algos:
                allocator = create_allocator(algo_name)
                result = Simulator(seeded_cfg, allocator).run(requests)
                m = result.metrics
                rows.append(
                    {
                        "pattern": pattern,
                        "seed": int(seed),
                        "algorithm": algo_name,
                        "avg_wait_s": m["avg_wait_s"],
                        "avg_travel_s": m["avg_travel_s"],
                        "avg_total_s": m["avg_total_s"],
                        "max_total_s": m["max_total_s"],
                        "num_rerequests": int(m["num_rerequests"]),
                        "num_completed": int(m["num_completed"]),
                    }
                )
    return rows


def write_benchmark_csv(rows: list[dict], path: str | Path) -> None:
    """Save benchmark rows to CSV."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=BENCHMARK_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _print_summary(rows: list[dict], patterns: Sequence[str], algos: Sequence[str]) -> None:
    grouped: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_algo: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        grouped[(row["pattern"], row["algorithm"])].append(row["avg_total_s"])
        by_algo[row["algorithm"]].append(row["avg_total_s"])

    header = f"{'pattern':<12}" + "".join(f"{a:>14}" for a in algos)
    print("\nAverage total time (s) across seeds:")
    print(header)
    print("-" * len(header))
    for pattern in patterns:
        line = f"{pattern:<12}"
        for algo in algos:
            vals = grouped[(pattern, algo)]
            mean = sum(vals) / len(vals) if vals else 0.0
            line += f"{mean:>13.2f}s"
        print(line)

    overall_line = f"{'overall':<12}"
    overall_means: dict[str, float] = {}
    for algo in algos:
        vals = by_algo[algo]
        mean = sum(vals) / len(vals) if vals else 0.0
        overall_means[algo] = mean
        overall_line += f"{mean:>13.2f}s"
    print("-" * len(header))
    print(overall_line)

    if "smart" in overall_means:
        baselines = [overall_means[a] for a in algos if a != "smart"]
        if baselines:
            best_base = min(baselines)
            if best_base > 0:
                pct = 100.0 * (best_base - overall_means["smart"]) / best_base
                print(
                    f"\nsmart vs best baseline ({best_base:.2f}s): "
                    f"{pct:+.1f}% total time reduction"
                )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark elevator allocation algorithms across traffic patterns and seeds."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("configs/tower.config.json"),
        help="Path to SimulationConfig JSON (default: configs/tower.config.json).",
    )
    parser.add_argument("--num", type=int, default=300, help="Requests per run (default: 300).")
    parser.add_argument(
        "--duration",
        type=float,
        default=1800.0,
        help="Time window in seconds (default: 1800).",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[1, 2, 3, 4, 5],
        help="List of seeds (default: 1 2 3 4 5).",
    )
    parser.add_argument(
        "--patterns",
        nargs="+",
        default=["up_peak", "down_peak", "mixed", "uniform"],
        help="Traffic patterns to benchmark.",
    )
    parser.add_argument(
        "--algos",
        nargs="+",
        default=["nearest", "round_robin", "smart"],
        help="Algorithms to benchmark.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/benchmark.csv"),
        help="Output CSV path (default: data/benchmark.csv).",
    )
    args = parser.parse_args(argv)

    config = load_config(args.config)
    rows = run_benchmark(
        config,
        num=args.num,
        duration=args.duration,
        seeds=args.seeds,
        patterns=args.patterns,
        algos=args.algos,
    )
    write_benchmark_csv(rows, args.out)
    _print_summary(rows, args.patterns, args.algos)
    print(f"Saved detailed results to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
