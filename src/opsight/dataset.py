"""Dataset persistence.

A task package is written as five files with a strict separation between what the evaluated
model may see (``task.json``) and what it must never see (``ground_truth.json``,
``evidence.json``, ``manifest.json``, ``render_manifest.json``).
"""

from __future__ import annotations

import json
from pathlib import Path

from .schemas import (
    EvidenceDocument,
    GroundTruth,
    RenderManifest,
    Scenario,
    Task,
    TaskManifest,
    TaskPackage,
)

TASK_FILE = "task.json"
GROUND_TRUTH_FILE = "ground_truth.json"
EVIDENCE_FILE = "evidence.json"
MANIFEST_FILE = "manifest.json"
RENDER_MANIFEST_FILE = "render_manifest.json"
SCENARIO_FILE = "scenario.json"
IMAGE_FILE = "image.png"


def write_package(package: TaskPackage, root: Path) -> Path:
    directory = root / package.task.task_id
    directory.mkdir(parents=True, exist_ok=True)

    (directory / TASK_FILE).write_text(
        json.dumps(package.task.model_dump(mode="json"), indent=2), encoding="utf-8"
    )
    (directory / GROUND_TRUTH_FILE).write_text(
        json.dumps(package.ground_truth.model_dump(mode="json"), indent=2), encoding="utf-8"
    )
    (directory / EVIDENCE_FILE).write_text(
        json.dumps(package.evidence.model_dump(mode="json"), indent=2), encoding="utf-8"
    )
    (directory / MANIFEST_FILE).write_text(
        json.dumps(package.manifest.model_dump(mode="json"), indent=2), encoding="utf-8"
    )
    (directory / RENDER_MANIFEST_FILE).write_text(
        json.dumps(package.render_manifest.model_dump(mode="json"), indent=2), encoding="utf-8"
    )
    return directory


def write_scenario(scenario: Scenario, root: Path) -> Path:
    directory = root / scenario.scenario_id
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / SCENARIO_FILE
    path.write_text(json.dumps(scenario.model_dump(mode="json"), indent=2), encoding="utf-8")
    return path


def read_package(directory: Path) -> TaskPackage:
    return TaskPackage(
        task=Task.model_validate(json.loads((directory / TASK_FILE).read_text(encoding="utf-8"))),
        ground_truth=GroundTruth.model_validate(
            json.loads((directory / GROUND_TRUTH_FILE).read_text(encoding="utf-8"))
        ),
        evidence=EvidenceDocument.model_validate(
            json.loads((directory / EVIDENCE_FILE).read_text(encoding="utf-8"))
        ),
        manifest=TaskManifest.model_validate(
            json.loads((directory / MANIFEST_FILE).read_text(encoding="utf-8"))
        ),
        render_manifest=RenderManifest.model_validate(
            json.loads((directory / RENDER_MANIFEST_FILE).read_text(encoding="utf-8"))
        ),
    )


def read_scenario(path: Path) -> Scenario:
    return Scenario.model_validate(json.loads(path.read_text(encoding="utf-8")))


def load_dataset(root: Path) -> list[TaskPackage]:
    """Load every task package under ``root``, sorted by task id."""
    packages: list[TaskPackage] = []
    for directory in sorted(p for p in root.iterdir() if p.is_dir()):
        if not (directory / TASK_FILE).exists():
            continue
        packages.append(read_package(directory))
    return packages


def load_scenarios(root: Path) -> dict[str, Scenario]:
    scenarios: dict[str, Scenario] = {}
    for path in sorted(root.glob(f"*/{SCENARIO_FILE}")):
        scenario = read_scenario(path)
        scenarios[scenario.scenario_id] = scenario
    return scenarios


def public_task_view(package: TaskPackage) -> dict:
    """Exactly what an evaluated model is allowed to receive."""
    return {
        "task_id": package.task.task_id,
        "image": IMAGE_FILE,
        "question": package.task.question,
        "options": package.task.options,
        "answer_type": package.task.answer_type.value,
    }
