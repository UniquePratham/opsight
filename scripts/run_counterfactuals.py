"""Run the two-directional counterfactual experiment over the demo dataset.

This is the evidence for the counterfactual claim: per family, how many answer-changing and
answer-invariant cases were requested, how many succeeded, and how many mutations were
invalid. A mutation that makes the template inapplicable is never counted as a success.
"""
from __future__ import annotations

import json
import argparse
from pathlib import Path

from opsight.dataset import load_dataset, load_scenarios
from opsight.validation.counterfactual import run_counterfactual_experiment
from opsight.validation.counterfactual_engine import CounterfactualReport

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "full"
OUTPUT = ROOT / "reports" / "counterfactual"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-family", type=int, default=3)
    args = parser.parse_args()
    packages = load_dataset(DATASET / "tasks")
    print(f"loaded {len(packages)} tasks")

    scenarios = load_scenarios(DATASET / "scenarios")
    print(f"loaded {len(scenarios)} scenarios")

    report = CounterfactualReport()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    from opsight.schemas import Family
    from playwright.sync_api import sync_playwright
    preferred = {"ocr_identification": "highest_metric", "threshold_reasoning": "exceeds_critical",
                 "chart_trend": "highest_chart_current", "cross_panel": "vibration_with_maintenance",
                 "spatial_layout": "schematic_position", "anomaly_detection": "anomaly_equipment"}
    sample = []
    for family in Family:
        candidates = [p for p in packages if p.task.family is family]
        candidates.sort(key=lambda p: (p.task.template != preferred[family.value], p.task.task_id))
        chosen = []
        for package in candidates:
            if package.task.scenario_id not in {p.task.scenario_id for p in chosen}:
                chosen.append(package)
            if len(chosen) == args.per_family:
                break
        if len(chosen) < args.per_family:
            raise ValueError(f"insufficient distinct scenarios for {family.value}")
        sample.extend(chosen)

    print(f"sampling {len(sample)} tasks, {args.per_family} per family")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--force-color-profile=srgb", "--font-render-hinting=none"])
        try:
            for package in sample:
                scenario = scenarios[package.task.scenario_id]
                cases = run_counterfactual_experiment(scenario, package, OUTPUT, browser=browser)
                for case in cases:
                    report.add(case)
                    print(f"  {case.family:22s} {case.kind.value:16s} {case.outcome.value:10s} {case.original_answer!r} -> {case.counterfactual_answer!r}", flush=True)
        finally:
            browser.close()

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
    return int(stats["invalid"] > 0 or stats["failed"] > 0 or stats["exhausted"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
