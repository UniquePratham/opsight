"""Python/TypeScript parity.

The two implementations use different PRNGs by design, so the contract is not a
bit-identical scenario. It is that the *algorithms* agree: given the same scenario, both
must produce the same questions, options, answers and validation verdicts.

These tests pin the Python side of that contract and the comparison logic itself.
"""

from __future__ import annotations

import json

import pytest

from opsight.generator import GenerationRequest, generate_scenario
from opsight.schemas import Complexity, Layout, Resolution, Theme
from opsight.validation.parity import build_fixture, compare, read_fixture, write_fixture


def _scenario(seed: int = 42):
    return generate_scenario(
        GenerationRequest(
            scenario_id="OPS-0001",
            seed=seed,
            layout=Layout.MULTI_COLUMN,
            theme=Theme.DARK,
            complexity=Complexity.MODERATE,
            resolution=Resolution(width=1600, height=900),
            inject_anomaly=True,
        )
    )


def test_fixture_records_questions_answers_and_verdicts(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    payload = fixture.as_dict()

    assert payload["scenario"]["scenario_id"] == "OPS-0001"
    assert payload["tasks"], "a fixture must contain at least one task"
    for task in payload["tasks"]:
        assert task["question"]
        assert len(task["options"]) == 4
        assert task["correct_answer"] in task["options"]
        assert task["evidence"], "every task must declare evidence"
    assert len(payload["validation"]) == len(payload["tasks"])


def test_fixture_round_trips_through_disk(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    path = write_fixture(fixture, tmp_path / "fixture.json")
    loaded = read_fixture(path)

    assert loaded["scenario"]["scenario_id"] == "OPS-0001"
    assert len(loaded["tasks"]) == len(fixture.tasks)


def test_identical_payloads_report_parity(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    payload = fixture.as_dict()
    report = compare(payload, payload)

    assert report["parity"] is True
    assert report["mismatches"] == []
    assert report["tasks_compared"] == len(payload["tasks"])


def test_a_different_answer_is_reported_as_a_mismatch(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    python_side = fixture.as_dict()

    typescript_side = json.loads(json.dumps(python_side))
    typescript_side["tasks"][0]["correct_answer"] = "WRONG-000"

    report = compare(python_side, typescript_side)
    assert report["parity"] is False
    assert any(m["field"] == "correct_answer" for m in report["mismatches"])


def test_a_different_question_is_reported_as_a_mismatch(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    python_side = fixture.as_dict()

    typescript_side = json.loads(json.dumps(python_side))
    typescript_side["tasks"][0]["question"] = "A different question?"

    report = compare(python_side, typescript_side)
    assert report["parity"] is False
    assert any(m["field"] == "question" for m in report["mismatches"])


def test_a_different_option_set_is_reported_as_a_mismatch(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    python_side = fixture.as_dict()

    typescript_side = json.loads(json.dumps(python_side))
    typescript_side["tasks"][0]["options"] = ["X-1", "X-2", "X-3", "X-4"]

    report = compare(python_side, typescript_side)
    assert report["parity"] is False
    assert any(m["field"] == "options" for m in report["mismatches"])


def test_a_different_validation_verdict_is_reported(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    python_side = fixture.as_dict()

    typescript_side = json.loads(json.dumps(python_side))
    typescript_side["validation"][0]["valid"] = not python_side["validation"][0]["valid"]

    report = compare(python_side, typescript_side)
    assert report["parity"] is False
    assert any(m["field"] == "valid" for m in report["mismatches"])


def test_a_missing_task_is_reported(tmp_path):
    fixture = build_fixture(_scenario(), tmp_path / "render")
    python_side = fixture.as_dict()

    typescript_side = json.loads(json.dumps(python_side))
    typescript_side["tasks"] = typescript_side["tasks"][1:]

    report = compare(python_side, typescript_side)
    assert report["parity"] is False
    assert any(m["detail"] == "missing in TypeScript" for m in report["mismatches"])


def test_the_same_seed_produces_the_same_fixture(tmp_path):
    """The Python side must be reproducible, or parity has no fixed point to compare to."""
    first = build_fixture(_scenario(seed=99), tmp_path / "a").as_dict()
    second = build_fixture(_scenario(seed=99), tmp_path / "b").as_dict()

    assert [t["question"] for t in first["tasks"]] == [t["question"] for t in second["tasks"]]
    assert [t["correct_answer"] for t in first["tasks"]] == [
        t["correct_answer"] for t in second["tasks"]
    ]


def test_option_order_and_missing_validation_cannot_pass_parity():
    left = {"tasks": [{"task_id": "T", "options": ["A", "B", "C", "D"]}], "validation": [{"task_id": "T", "valid": True}]}
    right = {"tasks": [{"task_id": "T", "options": ["B", "A", "C", "D"]}], "validation": []}
    result = compare(left, right)
    assert not result["parity"]
    assert {m["field"] for m in result["mismatches"]} == {"options", "validation"}
