"""Run manifests and reproducibility.

A result without its environment is an anecdote. These tests pin the provenance a manifest
must record, and the rule that history is never silently overwritten.
"""

from __future__ import annotations

import json

import pytest

from opsight.evaluation.manifest import (
    ModelSettings,
    RunManifest,
    build_manifest,
    dataset_fingerprint,
    read_manifest,
    reproducibility_command,
    write_manifest,
)


def _dataset(tmp_path):
    """A minimal dataset directory with two task manifests."""
    root = tmp_path / "dataset"
    for index, image_hash in enumerate(("a" * 64, "b" * 64)):
        directory = root / "tasks" / f"T{index:03d}"
        directory.mkdir(parents=True)
        (directory / "manifest.json").write_text(
            json.dumps({"task_id": f"T{index:03d}", "image_sha256": image_hash}),
            encoding="utf-8",
        )
    return root


def test_manifest_records_the_environment(tmp_path):
    manifest = build_manifest(
        run_id="run-001",
        dataset_root=_dataset(tmp_path),
        task_count=2,
        models=[ModelSettings(name="mirage", provider="mirage", input_mode="constrained_decision")],
        seed=42,
    )

    assert manifest.run_id == "run-001"
    assert manifest.python_version
    assert manifest.platform
    assert "pydantic" in manifest.dependencies
    assert manifest.seed == 42


def test_dataset_fingerprint_is_stable_and_content_based(tmp_path):
    root = _dataset(tmp_path)
    first = dataset_fingerprint(root)
    second = dataset_fingerprint(root)
    assert first == second
    assert len(first) == 32

    # Changing an image hash must change the fingerprint.
    (root / "tasks" / "T000" / "manifest.json").write_text(
        json.dumps({"task_id": "T000", "image_sha256": "c" * 64}), encoding="utf-8"
    )
    assert dataset_fingerprint(root) != first


def test_fingerprint_changes_when_question_or_reference_changes(tmp_path):
    root = _dataset(tmp_path)
    task = root / "tasks" / "T000" / "task.json"
    task.write_text(json.dumps({"question": "Which pump?", "options": ["A", "B", "C", "D"]}))
    first = dataset_fingerprint(root)
    task.write_text(json.dumps({"question": "Which heater?", "options": ["A", "B", "C", "D"]}))
    assert dataset_fingerprint(root) != first
    first = dataset_fingerprint(root)
    (task.parent / "ground_truth.json").write_text(json.dumps({"correct_answer": "B"}))
    assert dataset_fingerprint(root) != first


def test_manifest_round_trips(tmp_path):
    manifest = build_manifest(
        run_id="run-002",
        dataset_root=_dataset(tmp_path),
        task_count=2,
        models=[],
    )
    path = write_manifest(manifest, tmp_path / "out")
    loaded = read_manifest(path)

    assert loaded.run_id == "run-002"
    assert loaded.dataset_fingerprint == manifest.dataset_fingerprint


def test_a_different_run_cannot_overwrite_history(tmp_path):
    """Silently overwriting a manifest is how a benchmark loses its provenance."""
    root = _dataset(tmp_path)
    first = build_manifest(run_id="run-001", dataset_root=root, task_count=2, models=[])
    write_manifest(first, tmp_path / "out")

    second = build_manifest(run_id="run-002", dataset_root=root, task_count=2, models=[])
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_manifest(second, tmp_path / "out")


def test_the_same_run_can_be_rewritten(tmp_path):
    root = _dataset(tmp_path)
    manifest = build_manifest(run_id="run-001", dataset_root=root, task_count=2, models=[])
    write_manifest(manifest, tmp_path / "out")
    # Re-writing the same run id is idempotent, not a collision.
    write_manifest(manifest, tmp_path / "out")


def test_reproducibility_command_names_the_dataset_and_models(tmp_path):
    manifest = build_manifest(
        run_id="run-003",
        dataset_root=_dataset(tmp_path),
        task_count=2,
        models=[
            ModelSettings(name="mirage", provider="mirage"),
            ModelSettings(name="frontier", provider="openai_compatible"),
        ],
        seed=7,
    )
    command = reproducibility_command(manifest)
    assert "opssight evaluate" in command
    assert "--dataset" in command
    assert "mirage,frontier" in command
    assert "--seed 7" in command


def test_model_settings_record_the_input_mode(tmp_path):
    """A result is only interpretable if the manifest says what the model received."""
    settings = ModelSettings(
        name="mirage",
        provider="mirage",
        input_mode="constrained_decision",
        experiment_kind="option_discrimination",
    )
    manifest = build_manifest(
        run_id="run-004",
        dataset_root=_dataset(tmp_path),
        task_count=2,
        models=[settings],
    )
    payload = manifest.as_dict()
    assert payload["models"][0]["input_mode"] == "constrained_decision"
    assert payload["models"][0]["experiment_kind"] == "option_discrimination"
