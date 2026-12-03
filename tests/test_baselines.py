"""Baselines that establish what a model must beat.

A four-option benchmark has a 25% floor. Without stating it, a 30% result looks like weak
reasoning when it is barely above chance. These tests pin the floor, the position
distribution and the most-common-option shortcut.
"""

from __future__ import annotations

import pytest

from opsight.evaluation.baselines import (
    all_baselines,
    most_common_option_baseline,
    position_distribution,
    random_choice_baseline,
)
from opsight.schemas import (
    AnswerType,
    Complexity,
    Difficulty,
    EvidenceDocument,
    Family,
    GroundTruth,
    Layout,
    RenderManifest,
    Resolution,
    Task,
    TaskManifest,
    TaskPackage,
    Theme,
)


def _package(task_id: str, options: list[str], answer: str) -> TaskPackage:
    task = Task(
        task_id=task_id,
        scenario_id="OPS-0001",
        family=Family.OCR_IDENTIFICATION,
        template="t",
        question="q",
        options=options,
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=Difficulty.EASY,
        image_path="image.png",
        layout=Layout.GRID,
        theme=Theme.DARK,
        complexity=Complexity.SIMPLE,
        resolution=Resolution(width=1600, height=900),
    )
    return TaskPackage(
        task=task,
        ground_truth=GroundTruth(
            task_id=task_id,
            scenario_id="OPS-0001",
            correct_answer=answer,
            canonical_answer=answer.lower(),
            calculation_trace=[],
            difficulty=Difficulty.EASY,
            family=Family.OCR_IDENTIFICATION,
            template="t",
        ),
        evidence=EvidenceDocument(task_id=task_id, scenario_id="OPS-0001", evidence_regions=[], required_elements=[]),
        manifest=TaskManifest(
            task_id=task_id,
            scenario_id="OPS-0001",
            seed=1,
            generator_version="1.0.0",
            renderer_version="1.0.0",
            image_sha256="0" * 64,
            config_hash="abc",
            timestamp="2026-01-01T00:00:00",
        ),
        render_manifest=RenderManifest(
            scenario_id="OPS-0001",
            layout=Layout.GRID,
            theme=Theme.DARK,
            resolution=Resolution(width=1600, height=900),
            elements=[],
            image_sha256="0" * 64,
            image_path="image.png",
        ),
    )


def test_random_choice_floor_is_one_over_the_option_count():
    packages = [_package(f"T{i:03d}", ["A", "B", "C", "D"], "A") for i in range(100)]
    baseline = random_choice_baseline(packages)
    assert baseline.accuracy.value == pytest.approx(0.25)
    assert "4 options" in baseline.description


def test_random_choice_reads_the_arity_rather_than_hardcoding_a_quarter():
    """The floor is 1/arity, read from the tasks. The schema enforces four options today,
    so this pins the formula rather than a hypothetical three-option dataset."""
    packages = [_package(f"T{i:03d}", ["A", "B", "C", "D"], "A") for i in range(30)]
    baseline = random_choice_baseline(packages)
    arity = len(packages[0].task.options)
    assert baseline.accuracy.value == pytest.approx(1 / arity)
    assert f"{arity} options" in baseline.description


def test_position_distribution_detects_a_balanced_dataset():
    """A balanced dataset puts the answer at each position about equally often."""
    packages = []
    for index in range(40):
        position = index % 4
        options = ["A", "B", "C", "D"]
        packages.append(_package(f"T{index:03d}", options, options[position]))

    distribution = position_distribution(packages)
    assert distribution["counts"] == {"A": 10, "B": 10, "C": 10, "D": 10}
    assert distribution["uniform"] is True
    assert distribution["chi2"] == pytest.approx(0.0)


def test_position_distribution_detects_a_skew():
    """If the answer always sits at A, a model could score by always answering A."""
    packages = [_package(f"T{i:03d}", ["A", "B", "C", "D"], "A") for i in range(40)]
    distribution = position_distribution(packages)
    assert distribution["counts"]["A"] == 40
    assert distribution["uniform"] is False
    assert distribution["chi2"] > 7.81  # above the 0.05 critical value for 3 df


def test_most_common_option_baseline_catches_the_marginal_shortcut():
    """Always answering the most frequent answer is a real shortcut worth measuring."""
    packages = [_package(f"T{i:03d}", ["A", "B", "C", "D"], "A") for i in range(30)]
    packages += [_package(f"T{i:03d}", ["A", "B", "C", "D"], "B") for i in range(30, 40)]

    baseline = most_common_option_baseline(packages)
    assert baseline.accuracy.value == pytest.approx(0.75)
    assert "'A'" in baseline.description


def test_all_baselines_returns_every_figure():
    packages = [_package(f"T{i:03d}", ["A", "B", "C", "D"], "A") for i in range(20)]
    payload = all_baselines(packages)
    assert set(payload) == {"random_choice", "most_common_option", "position_distribution"}
    assert payload["random_choice"]["accuracy"]["value"] == pytest.approx(0.25)


def test_empty_dataset_does_not_crash():
    assert random_choice_baseline([]).accuracy.n == 0
    assert most_common_option_baseline([]).accuracy.n == 0
    assert position_distribution([])["total"] == 0
