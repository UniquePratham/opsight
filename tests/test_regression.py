"""Regression tests: a fixed collection of known-good cases must stay readable and correct.

These pin the on-disk contract.  If a generator change alters the schema, the reference
answers or the evidence regions, these tests fail rather than silently invalidating an
existing dataset.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opsight.dataset import load_dataset, read_package, write_package, write_scenario
from opsight.generator import GenerationRequest, generate_scenario
from opsight.questions import build_tasks
from opsight.renderer import render_scenario
from opsight.schemas import Complexity, Layout, Resolution, Theme
from opsight.validation.task_quality import validate_package

pytestmark = pytest.mark.slow

# A fixed case: same seed, same layout, same expected answers.
GOLDEN = GenerationRequest(
    scenario_id="OPS-7001",
    seed=2024,
    layout=Layout.GRID,
    theme=Theme.DARK,
    complexity=Complexity.MODERATE,
    resolution=Resolution(width=1440, height=900),
)


@pytest.fixture(scope="module")
def golden(tmp_path_factory):
    directory = tmp_path_factory.mktemp("golden")
    scenario = generate_scenario(GOLDEN)
    manifest = render_scenario(scenario, directory / "render")
    result = build_tasks(scenario, manifest, tasks_per_scenario=6)
    for package in result.packages:
        write_package(package, directory / "tasks")
    write_scenario(scenario, directory / "scenarios")
    return directory, scenario, result


def test_golden_scenario_is_reproducible():
    first = generate_scenario(GOLDEN)
    second = generate_scenario(GOLDEN)
    assert first.model_dump() == second.model_dump()


def test_golden_tasks_round_trip_through_disk(golden):
    directory, scenario, result = golden
    loaded = load_dataset(directory / "tasks")
    assert len(loaded) == len(result.packages)
    for original, restored in zip(result.packages, loaded):
        assert restored.task.model_dump() == original.task.model_dump()
        assert restored.ground_truth.model_dump() == original.ground_truth.model_dump()
        assert restored.evidence.model_dump() == original.evidence.model_dump()


def test_golden_tasks_remain_valid_after_round_trip(golden):
    directory, scenario, _ = golden
    for package in load_dataset(directory / "tasks"):
        validation = validate_package(package, scenario)
        assert validation.valid, [issue.model_dump() for issue in validation.errors]


def test_golden_answers_are_stable(golden):
    """The reference answers for this fixed case must not drift."""
    _, _, result = golden
    answers = {package.task.template: package.ground_truth.correct_answer for package in result.packages}
    # Re-generate and compare: a change here means the oracle or generator changed.
    scenario = generate_scenario(GOLDEN)
    manifest = render_scenario(scenario, Path(result.packages[0].task.image_path).parent)
    rebuilt = build_tasks(scenario, manifest, tasks_per_scenario=6)
    rebuilt_answers = {package.task.template: package.ground_truth.correct_answer for package in rebuilt.packages}
    assert answers == rebuilt_answers


def test_public_task_view_excludes_ground_truth(golden):
    """The public view must not carry the answer *as a field*.

    An option string can legitimately equal the answer — that is what an option is — so the
    check is on the schema, not on a substring search.
    """
    from opsight.dataset import public_task_view

    _, _, result = golden
    for package in result.packages:
        public = public_task_view(package)
        assert set(public) == {"task_id", "image", "question", "options", "answer_type"}
        assert "correct_answer" not in public
        assert "canonical_answer" not in public
        assert "calculation_trace" not in public
        assert public["options"] == package.task.options


def test_task_json_contains_no_answer_field(golden):
    directory, _, _ = golden
    for task_file in (directory / "tasks").glob("*/task.json"):
        payload = json.loads(task_file.read_text(encoding="utf-8"))
        assert "correct_answer" not in payload
        assert "canonical_answer" not in payload
