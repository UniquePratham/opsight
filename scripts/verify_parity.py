"""Run the actual TypeScript oracle and validator against materialized Python tasks."""

import json
import subprocess
from collections import Counter
from pathlib import Path

from opsight.dataset import load_dataset, load_scenarios
from opsight.validation.task_quality import validate_package

ROOT = Path(__file__).resolve().parents[1]


def main():
    packages = load_dataset(ROOT / "datasets" / "full" / "tasks")
    scenarios = load_scenarios(ROOT / "datasets" / "full" / "scenarios")
    output = ROOT / "reports" / "parity"
    output.mkdir(parents=True, exist_ok=True)
    fixtures = [{"scenario": scenarios[scenario_id].model_dump(mode="json"),
                 "manifest": next(p.render_manifest for p in packages if p.task.scenario_id == scenario_id).model_dump(mode="json"),
                 "packages": [p.model_dump(mode="json") for p in packages if p.task.scenario_id == scenario_id]}
                for scenario_id in sorted(scenarios)]
    (output / "fixtures.json").write_text(json.dumps(fixtures), encoding="utf-8")
    subprocess.run(["node", str(ROOT / "web" / "scripts" / "parity.cjs"), str(output / "fixtures.json"), str(output / "typescript.json")], check=True)
    ts = json.loads((output / "typescript.json").read_text(encoding="utf-8"))
    by_id = {r["task_id"]: r for r in ts["results"]}
    mismatches = []
    for package in packages:
        actual = by_id[package.task.task_id]
        expected = validate_package(package, scenarios[package.task.scenario_id])
        if actual.get("answer") != package.ground_truth.correct_answer or actual["valid"] != expected.valid:
            mismatches.append({"task_id": package.task.task_id, "template": package.task.template,
                               "expected_answer": package.ground_truth.correct_answer, "typescript": actual})
    report = {"tasks": len(packages), "scenarios": len(fixtures), "templates": len({p.task.template for p in packages}),
              "oracle_validation_mismatches": len(mismatches), "studio_reproducible": ts["studio_reproducible"],
              "mismatches": mismatches,
              "scope": "Materialized Python scenarios/questions/options/bounding boxes, independently recomputed TS answers and DOM validation. Seed generators and renderer geometry differ by design; no full seeded parity claim."}
    (output / "parity.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print({k: v for k, v in report.items() if k != "mismatches"})
    for item in mismatches[:12]:
        print(item["task_id"], item["template"], item["expected_answer"], item["typescript"].get("answer"), item["typescript"].get("error"))
    return int(bool(mismatches) or not ts["studio_reproducible"])


if __name__ == "__main__":
    raise SystemExit(main())
