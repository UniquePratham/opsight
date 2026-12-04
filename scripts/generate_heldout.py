"""Generate a fresh, previously undisclosed held-out set.

The published test split cannot be reused as an undisclosed one: its references were
public. This script generates brand-new scenarios with a disjoint seed range and a
disjoint scenario-id range, renders them, builds tasks, and keeps only tasks that pass the
registered validation checks. Nothing is copied from the existing dataset, so no image or
question can have appeared in a prior release.

Output: datasets/heldout-002 (scenarios, tasks, generation report).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from opsight.dataset import write_package, write_scenario
from opsight.generator import GenerationRequest, generate_scenario
from opsight.generator.quotas import calibrate_difficulty
from opsight.questions import build_tasks
from opsight.renderer import render_scenario
from opsight.schemas import Complexity, Family, Layout, Resolution, Theme
from opsight.validation.task_quality import validate_package

ROOT = Path(__file__).resolve().parents[1]
TARGET_PER_FAMILY = 12
MAX_ATTEMPTS = 260


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "datasets" / "heldout-002")
    parser.add_argument("--per-family", type=int, default=TARGET_PER_FAMILY)
    parser.add_argument("--seed-base", type=int, default=2_400_000)
    parser.add_argument("--start-index", type=int, default=9001)
    args = parser.parse_args()

    if args.output.exists() and any(args.output.iterdir()):
        raise SystemExit(f"{args.output} already exists; refusing to overwrite a held-out set")

    layouts = list(Layout)
    themes = list(Theme)
    complexities = list(Complexity)
    resolutions = [Resolution(width=1600, height=900), Resolution(width=1440, height=900),
                   Resolution(width=1280, height=720)]

    counts: Counter[Family] = Counter()
    rejected = Counter()
    attempts = 0
    index = args.start_index
    kept_scenarios = 0

    while attempts < MAX_ATTEMPTS and any(counts[f] < args.per_family for f in Family):
        attempts += 1
        scenario_id = f"OPS-{index:04d}"
        index += 1
        request = GenerationRequest(
            scenario_id=scenario_id,
            seed=args.seed_base + attempts,
            layout=layouts[attempts % len(layouts)],
            theme=themes[(attempts * 3) % len(themes)],
            complexity=complexities[(attempts * 5) % len(complexities)],
            resolution=resolutions[attempts % len(resolutions)],
            inject_anomaly=True,
            history_points=12,
        )
        scenario = generate_scenario(request)
        needed = tuple(f for f in Family if counts[f] < args.per_family)
        scenario_dir = args.output / "scenarios" / scenario_id
        try:
            manifest = render_scenario(scenario, scenario_dir)
        except Exception as exc:  # pragma: no cover - renderer failure
            rejected[f"render:{type(exc).__name__}"] += 1
            continue

        result = build_tasks(scenario, manifest, tasks_per_scenario=3, families=needed,
                             split="test")
        for template, _reason in result.rejected:
            rejected[template] += 1
        if not result.packages:
            continue

        accepted = []
        for package in result.packages:
            if counts[package.task.family] >= args.per_family:
                continue
            verdict = validate_package(package, scenario)
            if not verdict.valid:
                rejected[f"invalid:{package.task.family.value}"] += 1
                continue
            accepted.append(package)

        if not accepted:
            continue

        write_scenario(scenario, args.output / "scenarios")
        kept_scenarios += 1
        for package in accepted:
            write_package(package, args.output / "tasks")
            counts[package.task.family] += 1
            difficulty = calibrate_difficulty(package, scenario)
            print(f"  + {package.task.task_id} {package.task.family.value:22s} {difficulty.label.value}")

    report = {
        "dataset": str(args.output),
        "seed_base": args.seed_base,
        "scenario_id_range": [args.start_index, index - 1],
        "attempts": attempts,
        "scenarios_kept": kept_scenarios,
        "tasks": sum(counts.values()),
        "by_family": {f.value: counts[f] for f in Family},
        "target_per_family": args.per_family,
        "rejected": dict(sorted(rejected.items(), key=lambda kv: -kv[1])),
        "disclosure": "Generated after the previous release; no scenario, image or question is reused.",
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "generation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "rejected"}, indent=2))
    return 0 if all(counts[f] >= args.per_family for f in Family) else 1


if __name__ == "__main__":
    raise SystemExit(main())
