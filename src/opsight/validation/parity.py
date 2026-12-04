"""Python/TypeScript parity fixtures.

The project has two implementations of the same algorithms: the Python package and the
TypeScript port that runs in the browser Studio. Two implementations of one algorithm is a
divergence risk, so this module produces golden fixtures from the Python side that the
TypeScript side must reproduce.

The two implementations deliberately use different PRNGs — CPython's Mersenne Twister versus
xmur3 + mulberry32 — so a bit-identical scenario is not the contract. The contract is that
the *algorithms* agree: given the same scenario, both must produce the same thresholds,
readings, alarms, questions, options, answers and validation verdicts.

So the fixture is built in two layers:

``scenario``
    A fully materialised scenario, written as JSON. Both implementations read this, so the
    generator difference is factored out and the oracle, templates and validator are
    compared directly.

``derived``
    The questions, options, answers and validation verdicts the Python side computes from
    that scenario. The TypeScript side must reproduce these exactly.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..questions import build_tasks
from ..renderer import render_scenario
from ..schemas import Scenario
from ..validation.task_quality import validate_package


@dataclass
class ParityFixture:
    """One scenario plus everything both implementations must agree on."""

    scenario: Scenario
    tasks: list[dict]
    validation: list[dict]

    def as_dict(self) -> dict:
        return {
            "scenario": self.scenario.model_dump(mode="json"),
            "tasks": self.tasks,
            "validation": self.validation,
        }


def build_fixture(scenario: Scenario, output_dir: Path) -> ParityFixture:
    """Render a scenario and record what the Python side derives from it."""
    manifest = render_scenario(scenario, output_dir)
    result = build_tasks(scenario, manifest, tasks_per_scenario=6)

    tasks: list[dict] = []
    validation: list[dict] = []
    for package in result.packages:
        tasks.append(
            {
                "task_id": package.task.task_id,
                "family": package.task.family.value,
                "template": package.task.template,
                "question": package.task.question,
                "options": list(package.task.options),
                "correct_answer": package.ground_truth.correct_answer,
                "difficulty": package.task.difficulty.value,
                "requires_cross_panel": package.task.requires_cross_panel,
                "evidence": [region.element_id for region in package.evidence.evidence_regions],
            }
        )
        verdict = validate_package(package, scenario)
        validation.append(
            {
                "task_id": package.task.task_id,
                "valid": verdict.valid,
                "checks": list(verdict.checks_run),
                "errors": [issue.code for issue in verdict.errors],
            }
        )

    return ParityFixture(scenario=scenario, tasks=tasks, validation=validation)


def write_fixture(fixture: ParityFixture, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fixture.as_dict(), indent=2), encoding="utf-8")
    return path


def read_fixture(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def compare(python_side: dict, typescript_side: dict) -> dict:
    """Compare two fixture payloads field by field.

    Returns a report rather than raising, so a caller can see *which* field diverged. The
    comparison is on the derived layer only: the scenario is an input both sides read, so
    comparing it would test nothing.
    """
    mismatches: list[dict] = []

    python_tasks = {t["task_id"]: t for t in python_side.get("tasks", [])}
    ts_tasks = {t["task_id"]: t for t in typescript_side.get("tasks", [])}

    for task_id in sorted(set(python_tasks) | set(ts_tasks)):
        left = python_tasks.get(task_id)
        right = ts_tasks.get(task_id)
        if left is None:
            mismatches.append({"task_id": task_id, "field": "task", "detail": "missing in Python"})
            continue
        if right is None:
            mismatches.append({"task_id": task_id, "field": "task", "detail": "missing in TypeScript"})
            continue
        for field in ("family", "template", "question", "correct_answer", "difficulty", "requires_cross_panel", "evidence"):
            if left.get(field) != right.get(field):
                mismatches.append(
                    {
                        "task_id": task_id,
                        "field": field,
                        "python": left.get(field),
                        "typescript": right.get(field),
                    }
                )
        if left.get("options", []) != right.get("options", []):
            mismatches.append(
                {
                    "task_id": task_id,
                    "field": "options",
                    "python": left.get("options"),
                    "typescript": right.get("options"),
                }
            )

    python_validation = {v["task_id"]: v for v in python_side.get("validation", [])}
    ts_validation = {v["task_id"]: v for v in typescript_side.get("validation", [])}
    for task_id in sorted(set(python_validation) | set(ts_validation)):
        if task_id not in python_validation or task_id not in ts_validation:
            mismatches.append({"task_id": task_id, "field": "validation", "detail": "missing validation record"})
            continue
        if python_validation[task_id]["valid"] != ts_validation[task_id]["valid"]:
            mismatches.append(
                {
                    "task_id": task_id,
                    "field": "valid",
                    "python": python_validation[task_id]["valid"],
                    "typescript": ts_validation[task_id]["valid"],
                }
            )

    return {
        "tasks_compared": len(set(python_tasks) & set(ts_tasks)),
        "mismatches": mismatches,
        "parity": not mismatches,
    }
