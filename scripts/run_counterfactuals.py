"""Run the two-directional counterfactual experiment over the demo dataset.

This is the evidence for the counterfactual claim: per family, how many answer-changing and
answer-invariant cases were requested, how many succeeded, and how many mutations were
invalid. A mutation that makes the template inapplicable is never counted as a success.
"""
from __future__ import annotations

import json
from pathlib import Path

from opsight.dataset import load_dataset, load_scenarios
from opsight.validation.counterfactual import run_counterfactual_experiment
from opsight.validation.counterfactual_engine import CounterfactualReport

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "demo"
OUTPUT = ROOT / "reports" / "counterfactual"


def main() -> int:
    packages = load_dataset(DATASET / "tasks")
    print(f"loaded {len(packages)} tasks")

    scenarios = load_scenarios(DATASET / "scenarios")
    print(f"loaded {len(scenarios)} scenarios")

    report = CounterfactualReport()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    # One task per family, so every family gets coverage without re-rendering everything.
    seen: set[str] = set()
    sample = []
    for package in packages:
        family = package.task.family.value
        if family in seen:
            continue
        seen.add(family)
        sample.append(package)

    print(f"sampling {len(sample)} tasks, one per family")

    for package in sample:
        scenario = scenarios[package.task.scenario_id]
        cases = run_counterfactual_experiment(scenario, package, OUTPUT)
        for case in cases:
            report.add(case)
        for case in cases:
            print(
                f"  {case.family:22s} {case.kind.value:16s} {case.outcome.value:10s} "
                f"{case.original_answer!r} -> {case.counterfactual_answer!r}"
            )

    stats = report.statistics()
    print()
    print("=== summary ===")
    for key in (
        "total",
        "answer_changing_requested",
        "answer_changing_succeeded",
        "answer_changing_rate",
        "answer_invariant_requested",
        "answer_invariant_succeeded",
        "answer_invariant_rate",
        "invalid",
        "failed",
        "exhausted",
    ):
        print(f"  {key:30s} {stats[key]}")

    print()
    print("=== by family ===")
    for family, entry in sorted(stats["by_family"].items()):
        print(f"  {family:22s} {entry}")

    (OUTPUT / "counterfactual.json").write_text(json.dumps(report.as_dict(), indent=2), encoding="utf-8")
    print(f"\nwrote {OUTPUT / 'counterfactual.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
