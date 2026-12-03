"""Top up the held-out test split so every family has at least a usable sample.

The split is assigned by a hash of the scenario, so a family can end up under-represented in
the test set purely by chance. This script generates additional scenarios and keeps only the
tasks that land in the test split *and* belong to a family that is short, until every family
reaches its target.

It never moves a task from a development scenario into the test split: that would leak the
image across the boundary. New scenarios are generated instead, which is the only way to add
test tasks without breaking the grouping.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from opsight.dataset import load_dataset, load_scenarios, write_package, write_scenario
from opsight.generator import GenerationRequest, generate_scenario
from opsight.generator.quotas import Split, assign_split, calibrate_difficulty
from opsight.questions import build_tasks
from opsight.renderer import render_scenario
from opsight.schemas import Complexity, Family, Layout, Resolution, Theme

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "full"
TARGET_PER_FAMILY = 12
MAX_ATTEMPTS = 400


def main() -> int:
    packages = load_dataset(DATASET / "tasks")
    scenarios = load_scenarios(DATASET / "scenarios")

    test_counts: Counter[Family] = Counter()
    for package in packages:
        if assign_split(scenarios[package.task.scenario_id]) is Split.TEST:
            test_counts[package.task.family] += 1

    print("current test split:")
    for family in Family:
        print(f"  {family.value:22s} {test_counts[family]:3d}  (target {TARGET_PER_FAMILY})")

    short = {family for family in Family if test_counts[family] < TARGET_PER_FAMILY}
    if not short:
        print("every family already meets the target")
        return 0

    # Start above the existing scenario ids so nothing is overwritten.
    next_index = max(int(s.scenario_id.split("-")[1]) for s in scenarios.values()) + 1
    added = 0
    attempts = 0

    # Held-out layouts are reserved for the test split, so generating them raises the
    # chance that a new scenario lands in test.
    layouts = [Layout.ALARM_FOCUSED, Layout.EQUIPMENT_CENTRIC, Layout.GRID, Layout.SIDEBAR]
    themes = [Theme.DARK, Theme.LIGHT, Theme.HIGH_CONTRAST, Theme.COMPACT]
    complexities = [Complexity.SIMPLE, Complexity.MODERATE, Complexity.DENSE]
    resolutions = [Resolution(width=1600, height=900), Resolution(width=1440, height=900)]

    while short and attempts < MAX_ATTEMPTS:
        attempts += 1
        scenario_id = f"OPS-{next_index:04d}"
        next_index += 1
        request = GenerationRequest(
            scenario_id=scenario_id,
            seed=900_000 + attempts,
            layout=layouts[attempts % len(layouts)],
            theme=themes[attempts % len(themes)],
            complexity=complexities[attempts % len(complexities)],
            resolution=resolutions[attempts % len(resolutions)],
            inject_anomaly=True,
            history_points=12,
        )
        scenario = generate_scenario(request)

        # Only keep scenarios that land in the test split; anything else would unbalance
        # the other splits for no benefit.
        if assign_split(scenario) is not Split.TEST:
            continue

        scenario_dir = DATASET / "scenarios" / scenario_id
        try:
            manifest = render_scenario(scenario, scenario_dir)
        except Exception:
            continue

        result = build_tasks(
            scenario,
            manifest,
            tasks_per_scenario=3,
            families=tuple(short),
            split=Split.TEST.value,
        )
        if not result.packages:
            continue

        write_scenario(scenario, DATASET / "scenarios")
        for package in result.packages:
            family = package.task.family
            if test_counts[family] >= TARGET_PER_FAMILY:
                continue
            write_package(package, DATASET / "tasks")
            test_counts[family] += 1
            added += 1
            print(f"  + {package.task.task_id} {family.value} -> {test_counts[family]}")

        short = {family for family in Family if test_counts[family] < TARGET_PER_FAMILY}

    print()
    print(f"added {added} test tasks in {attempts} attempts")
    print("final test split:")
    for family in Family:
        print(f"  {family.value:22s} {test_counts[family]:3d}")

    (ROOT / "reports" / "research").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports" / "research" / "test_split_topup.json").write_text(
        json.dumps(
            {
                "target_per_family": TARGET_PER_FAMILY,
                "attempts": attempts,
                "added": added,
                "final": {family.value: test_counts[family] for family in Family},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
