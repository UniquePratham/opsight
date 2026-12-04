"""Retain the original seven breaks and exercise eight targeted evidence defects."""

from __future__ import annotations

import json
from pathlib import Path

from opsight.dataset import load_dataset, load_scenarios
from opsight.validation.mutation import (
    _corrupt_alarm, _corrupt_chart, _corrupt_schematic, mutation_summary, run_mutations,
)
from opsight.validation.task_quality import validate_package

ROOT = Path(__file__).resolve().parents[1]


def replace_element(package, element_id, **values):
    elements = [e.model_copy(update=values) if e.element_id == element_id else e for e in package.render_manifest.elements]
    return package.model_copy(update={"render_manifest": package.render_manifest.model_copy(update={"elements": elements})})


def main():
    packages = load_dataset(ROOT / "datasets" / "full" / "tasks")
    scenarios = load_scenarios(ROOT / "datasets" / "full" / "scenarios")
    choose = lambda template: next(p for p in packages if p.task.template == template)
    legacy_package = packages[0]
    legacy = run_mutations(legacy_package, scenarios[legacy_package.task.scenario_id])
    cases = []
    for name, template in [
        ("missing_sensor_reading", "highest_metric"), ("incorrect_equipment_association", "alarm_equipment"),
        ("altered_threshold", "exceeds_critical"), ("changed_chart_geometry", "highest_chart_current"),
        ("hidden_warning_text", "warning_band"), ("changed_spatial_position", "schematic_position"),
        ("screenshot_clipping", "highest_metric"), ("contradictory_visible_label", "anomaly_equipment"),
    ]:
        package = choose(template)
        if name == "missing_sensor_reading":
            element_id = package.evidence.evidence_regions[0].element_id
            elements = [e for e in package.render_manifest.elements if e.element_id != element_id]
            mutated = package.model_copy(update={"render_manifest": package.render_manifest.model_copy(update={"elements": elements})})
        elif name == "incorrect_equipment_association":
            mutated = _corrupt_alarm(package, package.ground_truth.correct_answer)
        elif name == "altered_threshold":
            element_id = next(r.element_id for r in package.evidence.evidence_regions if r.element_id.startswith("threshold-") and r.element_id.endswith("critical"))
            mutated = replace_element(package, element_id, text="999999")
        elif name == "changed_chart_geometry":
            mutated = _corrupt_chart(package, package.ground_truth.correct_answer)
        elif name == "hidden_warning_text":
            element_id = next(r.element_id for r in package.evidence.evidence_regions if r.element_id.endswith("warning"))
            mutated = replace_element(package, element_id, visible=False)
        elif name == "changed_spatial_position":
            mutated = _corrupt_schematic(package, package.ground_truth.correct_answer)
        elif name == "screenshot_clipping":
            regions = [r.model_copy(update={"bbox_normalized": (0.9, 0.9, 1.2, 1.2)}) for r in package.evidence.evidence_regions]
            mutated = package.model_copy(update={"evidence": package.evidence.model_copy(update={"evidence_regions": regions})})
        else:
            target = package.ground_truth.correct_answer
            implied = scenarios[package.task.scenario_id].derived_status(scenarios[package.task.scenario_id].equipment_by_id(target))
            mutated = replace_element(package, f"equip-{target}-status", text=implied.value)
        if mutated == package:
            raise ValueError(f"no-op mutation: {name}")
        verdict = validate_package(mutated, scenarios[package.task.scenario_id])
        cases.append({"name": name, "task_id": package.task.task_id, "detected": not verdict.valid,
                      "errors": [issue.code for issue in verdict.errors], "scope": "manifest corruption, not full rerender"})
    result = {"legacy": {**mutation_summary(legacy), "cases": [r.as_dict() for r in legacy]},
              "targeted": {"total": len(cases), "detected": sum(c["detected"] for c in cases), "cases": cases}}
    output = ROOT / "reports" / "release" / "mutations.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("legacy", result["legacy"]["detected"], "/", result["legacy"]["total"])
    print("targeted", result["targeted"]["detected"], "/", len(cases))
    for case in cases:
        print(case["name"], case["detected"], case["errors"])
    return int(result["legacy"]["survived"] > 0 or not all(c["detected"] for c in cases))


if __name__ == "__main__":
    raise SystemExit(main())
