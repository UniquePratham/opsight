"""Versioned dataset identity shared by evaluation, publication and documentation."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .dataset import load_dataset, load_scenarios
from .evaluation.manifest import dataset_fingerprint
from .generator.quotas import assign_split, split_summary
from .schemas import GENERATOR_VERSION


def build_benchmark_manifest(root: Path, version: str) -> dict:
    packages = load_dataset(root / "tasks")
    scenarios = load_scenarios(root / "scenarios")
    if not packages:
        raise ValueError("cannot release an empty dataset")
    images: dict[str, str] = {}
    for package in packages:
        image = Path(package.task.image_path)
        if not image.exists():
            raise FileNotFoundError(image)
        image_hash = hashlib.sha256(image.read_bytes()).hexdigest()
        if image_hash != package.manifest.image_sha256:
            raise ValueError(f"image hash mismatch for {package.task.task_id}")
        scenario_id = package.task.scenario_id
        previous = images.setdefault(image_hash, scenario_id)
        if previous != scenario_id:
            raise ValueError(f"duplicate dashboard in {previous} and {scenario_id}")
    splits = split_summary(packages, scenarios)
    dimensions = {}
    for split in splits:
        selected = [p for p in packages if assign_split(scenarios[p.task.scenario_id]).value == split]
        dimensions[split] = {
            key: dict(Counter(value(p) for p in selected))
            for key, value in {
                "family": lambda p: p.task.family.value,
                "difficulty": lambda p: p.task.difficulty.value,
                "layout": lambda p: p.task.layout.value,
                "resolution": lambda p: p.task.resolution.label,
                "theme": lambda p: p.task.theme.value,
                "scenario": lambda p: p.task.scenario_id,
                "template": lambda p: p.task.template,
            }.items()
        }
    return {
        "benchmark_version": version,
        "generator_version": GENERATOR_VERSION,
        "dataset_fingerprint": dataset_fingerprint(root),
        "fingerprint_algorithm": "sha256-task-content-v2-truncated-128",
        "scenario_count": len(scenarios),
        "task_count": len(packages),
        "split_counts": {key: value["tasks"] for key, value in splits.items()},
        "split_distributions": dimensions,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "historical_test_disclosure": "Previously published with references; cannot be claimed undisclosed.",
    }


def write_benchmark_manifest(manifest: dict, path: Path) -> None:
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing["benchmark_version"] == manifest["benchmark_version"]:
            if existing["dataset_fingerprint"] != manifest["dataset_fingerprint"]:
                raise ValueError("dataset changed without a new benchmark version")
            manifest["created_at"] = existing["created_at"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
