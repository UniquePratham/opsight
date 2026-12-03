"""Paired comparison, McNemar, bootstrap and error taxonomy.

The claims under test:

1. Two models are compared only on the tasks both answered.
2. McNemar uses only the discordant pairs.
3. The bootstrap interval is stable and contains the observed difference.
4. A wrong answer is classified by what kind of mistake it was.
"""

from __future__ import annotations

import pytest

from opsight.evaluation.comparison import (
    ErrorCategory,
    classify_error,
    comparable_groups,
    compare_paired,
    error_distribution,
)
from opsight.schemas import (
    AnswerType,
    Complexity,
    Difficulty,
    EvidenceDocument,
    Family,
    GroundTruth,
    Layout,
    Prediction,
    PredictionStatus,
    RenderManifest,
    Resolution,
    Task,
    TaskManifest,
    TaskPackage,
    Theme,
)


def _package(task_id: str, family: Family, answer: str = "A") -> TaskPackage:
    task = Task(
        task_id=task_id,
        scenario_id="OPS-0001",
        family=family,
        template="t",
        question="q",
        options=["A", "B", "C", "D"],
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
            family=family,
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


def _pred(task_id: str, model: str, status: PredictionStatus, answer: str | None = None) -> Prediction:
    return Prediction(task_id=task_id, model=model, status=status, predicted_answer=answer)


# --------------------------------------------------------------------------------------
# Paired comparison
# --------------------------------------------------------------------------------------
def test_comparison_uses_only_the_common_tasks():
    """A model that answered 3 tasks and one that answered 5 share 3, not 5."""
    packages = [_package(f"T{i:03d}", Family.OCR_IDENTIFICATION) for i in range(5)]

    a = [
        _pred("T000", "a", PredictionStatus.CORRECT, "A"),
        _pred("T001", "a", PredictionStatus.CORRECT, "A"),
        _pred("T002", "a", PredictionStatus.INCORRECT, "B"),
    ]
    b = [
        _pred("T000", "b", PredictionStatus.CORRECT, "A"),
        _pred("T001", "b", PredictionStatus.INCORRECT, "B"),
        _pred("T002", "b", PredictionStatus.CORRECT, "A"),
        _pred("T003", "b", PredictionStatus.CORRECT, "A"),
        _pred("T004", "b", PredictionStatus.CORRECT, "A"),
    ]

    comparison = compare_paired("a", "b", packages, a, b)
    assert comparison.common_tasks == 3
    assert comparison.a_correct == 2
    assert comparison.b_correct == 2
    assert comparison.a_only == 1
    assert comparison.b_only == 1
    assert comparison.both_correct == 1


def test_mcnemar_uses_only_discordant_pairs():
    """Concordant pairs carry no information about which model is better."""
    packages = [_package(f"T{i:03d}", Family.OCR_IDENTIFICATION) for i in range(20)]

    # 10 both correct, 10 both wrong: no discordant pairs, so no evidence of a difference.
    a = [_pred(f"T{i:03d}", "a", PredictionStatus.CORRECT, "A") for i in range(10)]
    a += [_pred(f"T{i:03d}", "a", PredictionStatus.INCORRECT, "B") for i in range(10, 20)]
    b = [_pred(f"T{i:03d}", "b", PredictionStatus.CORRECT, "A") for i in range(10)]
    b += [_pred(f"T{i:03d}", "b", PredictionStatus.INCORRECT, "B") for i in range(10, 20)]

    comparison = compare_paired("a", "b", packages, a, b)
    assert comparison.a_only == 0
    assert comparison.b_only == 0
    assert comparison.mcnemar_p == pytest.approx(1.0)
    assert comparison.difference == pytest.approx(0.0)


def test_a_clear_difference_is_significant():
    packages = [_package(f"T{i:03d}", Family.OCR_IDENTIFICATION) for i in range(20)]

    # a is right on 15, b is right on 5, and they disagree on 10 tasks.
    a = [_pred(f"T{i:03d}", "a", PredictionStatus.CORRECT, "A") for i in range(15)]
    a += [_pred(f"T{i:03d}", "a", PredictionStatus.INCORRECT, "B") for i in range(15, 20)]
    b = [_pred(f"T{i:03d}", "b", PredictionStatus.CORRECT, "A") for i in range(5)]
    b += [_pred(f"T{i:03d}", "b", PredictionStatus.INCORRECT, "B") for i in range(5, 20)]

    comparison = compare_paired("a", "b", packages, a, b)
    assert comparison.a_only == 10
    assert comparison.b_only == 0
    assert comparison.mcnemar_p < 0.01
    assert comparison.difference > 0


def test_bootstrap_interval_contains_the_observed_difference():
    packages = [_package(f"T{i:03d}", Family.OCR_IDENTIFICATION) for i in range(30)]
    a = [_pred(f"T{i:03d}", "a", PredictionStatus.CORRECT, "A") for i in range(20)]
    a += [_pred(f"T{i:03d}", "a", PredictionStatus.INCORRECT, "B") for i in range(20, 30)]
    b = [_pred(f"T{i:03d}", "b", PredictionStatus.CORRECT, "A") for i in range(10)]
    b += [_pred(f"T{i:03d}", "b", PredictionStatus.INCORRECT, "B") for i in range(10, 30)]

    comparison = compare_paired("a", "b", packages, a, b)
    assert comparison.ci_low is not None and comparison.ci_high is not None
    assert comparison.ci_low <= comparison.difference <= comparison.ci_high


def test_a_small_common_subset_is_not_comparable():
    packages = [_package(f"T{i:03d}", Family.OCR_IDENTIFICATION) for i in range(5)]
    a = [_pred(f"T{i:03d}", "a", PredictionStatus.CORRECT, "A") for i in range(3)]
    b = [_pred(f"T{i:03d}", "b", PredictionStatus.CORRECT, "A") for i in range(3)]

    comparison = compare_paired("a", "b", packages, a, b)
    assert comparison.common_tasks == 3
    assert comparison.comparable is False


def test_abstentions_are_excluded_from_the_paired_set():
    """An abstention is not a scorable outcome, so it cannot be a paired observation."""
    packages = [_package(f"T{i:03d}", Family.OCR_IDENTIFICATION) for i in range(5)]
    a = [_pred(f"T{i:03d}", "a", PredictionStatus.CORRECT, "A") for i in range(5)]
    b = [_pred(f"T{i:03d}", "b", PredictionStatus.ABSTAINED) for i in range(5)]

    comparison = compare_paired("a", "b", packages, a, b)
    assert comparison.common_tasks == 0


# --------------------------------------------------------------------------------------
# Error taxonomy
# --------------------------------------------------------------------------------------
def test_a_non_scorable_status_is_an_invalid_output():
    package = _package("T001", Family.CHART_TREND)
    prediction = _pred("T001", "m", PredictionStatus.TIMEOUT)
    assert classify_error(package, prediction) is ErrorCategory.INVALID_OUTPUT


def test_a_wrong_chart_answer_is_a_chart_failure():
    package = _package("T001", Family.CHART_TREND, answer="F-414")
    prediction = _pred("T001", "m", PredictionStatus.INCORRECT, "P-242")
    assert classify_error(package, prediction) is ErrorCategory.CHART_INTERPRETATION


def test_a_near_miss_numeric_answer_is_distractor_confusion():
    """A value close to the correct one is a discrimination failure, not a reasoning one."""
    package = _package("T001", Family.OCR_IDENTIFICATION, answer="61.2")
    prediction = _pred("T001", "m", PredictionStatus.INCORRECT, "61.4")
    assert classify_error(package, prediction) is ErrorCategory.DISTRACTOR_CONFUSION


def test_a_far_numeric_answer_is_the_family_failure():
    package = _package("T001", Family.OCR_IDENTIFICATION, answer="61.2")
    prediction = _pred("T001", "m", PredictionStatus.INCORRECT, "12.0")
    assert classify_error(package, prediction) is ErrorCategory.OCR_FAILURE


def test_error_distribution_counts_every_non_correct_prediction():
    packages = [
        _package("T001", Family.CHART_TREND, answer="F-414"),
        _package("T002", Family.SPATIAL_LAYOUT, answer="P-127"),
        _package("T003", Family.OCR_IDENTIFICATION, answer="A"),
    ]
    predictions = [
        _pred("T001", "m", PredictionStatus.INCORRECT, "P-242"),
        _pred("T002", "m", PredictionStatus.INCORRECT, "H-451"),
        _pred("T003", "m", PredictionStatus.CORRECT, "A"),
        _pred("T003", "m", PredictionStatus.TIMEOUT),
    ]

    distribution = error_distribution(packages, predictions)
    assert distribution["chart_interpretation"] == 1
    assert distribution["spatial_reasoning"] == 1
    assert distribution["invalid_output"] == 1
    # A correct prediction is not an error.
    assert sum(distribution.values()) == 3


def test_models_are_grouped_by_experiment_kind():
    """A perception run and a reasoning run must not be ranked against each other."""
    models = [
        {"model": "mirage", "metrics": {"experiment_kind": "option_discrimination"}},
        {"model": "mirage-ocr", "metrics": {"experiment_kind": "ocr"}},
        {"model": "frontier", "metrics": {"experiment_kind": "visual_reasoning"}},
    ]
    groups = comparable_groups(models)
    assert groups["option_discrimination"] == ["mirage"]
    assert groups["ocr"] == ["mirage-ocr"]
    assert groups["visual_reasoning"] == ["frontier"]
