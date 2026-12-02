"""Generate a demo dataset and print a summary.

Usage:
    python scripts/generate_demo.py --count 20 --seed 42 --output datasets/demo
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from opsight.config import configure_logging, load_config
from opsight.pipeline import generate_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate an OpsSight demo dataset.")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("datasets/demo"))
    parser.add_argument("--tasks-per-scenario", type=int, default=3)
    args = parser.parse_args()

    configure_logging("INFO")
    config = load_config()
    report = generate_dataset(
        args.output,
        count=args.count,
        seed=args.seed,
        config=config.generation,
        tasks_per_scenario=args.tasks_per_scenario,
    )
    print(json.dumps(report.as_dict(), indent=2))
    return 0 if report.invalid_tasks == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
