"""Evaluation tests: scoring taxonomy, metrics and confidence intervals."""

from __future__ import annotations

import pytest

from opsight.evaluation.metrics import compute_metrics, rate, wilson_interval
from opsight.evaluation.scorer import score_prediction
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


def _package(task_id: str = "OPS-0001-T01", answer: str = "P-204", family=Family.OCR_IDENTIFICATION) -> TaskPackage:
    task = Task(
        task_id=task_id,
        scenario_id="OPS-0001",
        family=family,
        template="highest_metric",
        question="Which equipment shows the highest temperature?",
        options=["P-204", "M-102", "C-301", "V-405"],
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=Difficulty.EASY,
        image_path="image.png",
        layout=Layout.GRID,
        theme=Theme.DARK,
        complexity=Complexity.SIMPLE,
        resolution=Resolution(width=1440, height=900),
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
            template="highest_metric",
        ),
        evidence=EvidenceDocument(task_id=task_id, scenario_id="OPS-0001", evidence_regions=[], required_elements=[]),
        manifest=TaskManifest(
            task_id=task_id,
            scenario_id="OPS-0001",
            seed=1,
            generator_version="1",
            renderer_version="1",
            image_sha256="0" * 64,
            config_hash="x",
            timestamp="2026-01-01 00:00:00",
        ),
        render_manifest=RenderManifest(
            scenario_id="OPS-0001",
            layout=Layout.GRID,
            theme=Theme.DARK,
            resolution=Resolution(width=1440, height=900),
            elements=[],
            image_sha256="0" * 64,
            image_path="image.png",
        ),
    )


def _prediction(status: PredictionStatus, answer: str | None = None, task_id: str = "OPS-0001-T01") -> Prediction:
    return Prediction(task_id=task_id, model="test", status=status, predicted_answer=answer)


def test_rejected_tasks_are_excluded_from_the_scoring_population():
    """A task the audit rejects must not contribute to any accuracy denominator.

    The release advertised 309 generated tasks while only 304 passed validation, yet the
    model metrics still divided by 309. That mixes a generated population with an accepted
    one, so a rejected task could be scored correct and inflate the headline.
    """
    accepted = _package("OPS-0001-T01")
    rejected = _package("OPS-0002-T01")
    predictions = [
        _prediction(PredictionStatus.CORRECT, "P-204", "OPS-0001-T01"),
        _prediction(PredictionStatus.CORRECT, "P-204", "OPS-0002-T01"),
    ]
    metrics = compute_metrics("test", [accepted, rejected], predictions, excluded={"OPS-0002-T01"})
    assert metrics.total_tasks == 1
    assert metrics.scorable == 1
    assert metrics.correct == 1
    assert metrics.excluded == 1
    assert metrics.status_counts.get("excluded") == 1
    assert len(metrics.by_family.get("ocr_identification", [])) == 1


def test_excluded_task_cannot_be_scored_correct():
    """An excluded prediction is recorded as excluded, never as a correct answer."""
    accepted = _package("OPS-0001-T01")
    rejected = _package("OPS-0002-T01")
    predictions = [_prediction(PredictionStatus.CORRECT, "P-204", "OPS-0002-T01")]
    metrics = compute_metrics("test", [accepted, rejected], predictions, excluded={"OPS-0002-T01"})
    assert metrics.correct == 0
    assert metrics.scorable == 0
    assert metrics.accuracy.value is None


# -- scoring ---------------------------------------------------------------------
def test_correct_answer_is_scored_correct():
    package = _package()
    scored = score_prediction(package, _prediction(PredictionStatus.CORRECT, "P-204"))
    assert scored.status is PredictionStatus.CORRECT


def test_wrong_answer_is_scored_incorrect():
    package = _package()
    scored = score_prediction(package, _prediction(PredictionStatus.CORRECT, "M-102"))
    assert scored.status is PredictionStatus.INCORRECT


def test_scoring_is_case_and_punctuation_insensitive():
    package = _package(answer="Line A")
    scored = score_prediction(package, _prediction(PredictionStatus.CORRECT, "line a"))
    assert scored.status is PredictionStatus.CORRECT


@pytest.mark.parametrize(
    "status",
    [
        PredictionStatus.TIMEOUT,
        PredictionStatus.PROVIDER_ERROR,
        PredictionStatus.UNPARSEABLE,
        PredictionStatus.UNSUPPORTED,
        PredictionStatus.SKIPPED,
    ],
)
def test_infrastructure_failures_are_never_scored_as_incorrect(status):
    package = _package()
    scored = score_prediction(package, _prediction(status))
    assert scored.status is status


# -- metrics ---------------------------------------------------------------------
def test_accuracy_excludes_non_scorable_predictions():
    packages = [_package(f"T{i}") for i in range(4)]
    predictions = [
        _prediction(PredictionStatus.CORRECT, "P-204", "T0"),
        _prediction(PredictionStatus.INCORRECT, "M-102", "T1"),
        _prediction(PredictionStatus.TIMEOUT, None, "T2"),
        _prediction(PredictionStatus.UNPARSEABLE, None, "T3"),
    ]
    metrics = compute_metrics("test", packages, predictions)
    assert metrics.total_tasks == 4
    assert metrics.scorable == 2
    assert metrics.correct == 1
    assert metrics.accuracy.value == pytest.approx(0.5)
    assert metrics.failure_rate.value == pytest.approx(0.25)
    assert metrics.invalid_output_rate.value == pytest.approx(0.25)


def test_metrics_group_by_family_and_difficulty():
    packages = [
        _package("T0", family=Family.OCR_IDENTIFICATION),
        _package("T1", family=Family.CROSS_PANEL),
    ]
    predictions = [
        _prediction(PredictionStatus.CORRECT, "P-204", "T0"),
        _prediction(PredictionStatus.INCORRECT, "M-102", "T1"),
    ]
    metrics = compute_metrics("test", packages, predictions)
    assert metrics.by_family["ocr_identification"] == [True]
    assert metrics.by_family["cross_panel"] == [False]


def test_metrics_with_no_scorable_predictions_report_none():
    packages = [_package("T0")]
    predictions = [_prediction(PredictionStatus.TIMEOUT, None, "T0")]
    metrics = compute_metrics("test", packages, predictions)
    assert metrics.accuracy.value is None
    assert metrics.accuracy.n == 0


def test_latency_stats_are_reported_with_sample_size():
    packages = [_package("T0"), _package("T1")]
    predictions = [
        Prediction(task_id="T0", model="test", status=PredictionStatus.CORRECT, predicted_answer="P-204", latency_ms=100.0),
        Prediction(task_id="T1", model="test", status=PredictionStatus.CORRECT, predicted_answer="P-204", latency_ms=300.0),
    ]
    metrics = compute_metrics("test", packages, predictions)
    stats = metrics.latency_stats()
    assert stats["n"] == 2
    assert stats["median_ms"] == pytest.approx(200.0)


# -- confidence intervals --------------------------------------------------------
def test_wilson_interval_bounds_are_inside_the_unit_range():
    for successes, n in [(0, 5), (5, 5), (1, 3), (50, 100)]:
        low, high = wilson_interval(successes, n)
        assert 0.0 <= low <= high <= 1.0


def test_wilson_interval_is_wider_for_small_samples():
    _, high_small = wilson_interval(5, 10)
    low_small, _ = wilson_interval(5, 10)
    _, high_large = wilson_interval(500, 1000)
    low_large, _ = wilson_interval(500, 1000)
    assert (high_small - low_small) > (high_large - low_large)


def test_wilson_interval_of_zero_sample_is_none():
    assert wilson_interval(0, 0) == (None, None)


def test_rate_reports_its_sample_size():
    result = rate(3, 10)
    assert result.value == pytest.approx(0.3)
    assert result.n == 10
    assert result.successes == 3


def test_partial_run_keeps_requested_denominator():
    metrics = compute_metrics("test", [_package("T0"), _package("T1")], [
        _prediction(PredictionStatus.CORRECT, "P-204", "T0"),
    ])
    assert metrics.total_tasks == 2
    assert metrics.as_dict()["attempted"] == 1
    assert metrics.coverage.value == 0.5


@pytest.mark.parametrize("ids", [("T0", "T0"), ("T0", "unknown")])
def test_bad_prediction_accounting_is_rejected(ids):
    with pytest.raises(ValueError, match="duplicate|unknown"):
        compute_metrics("test", [_package("T0"), _package("T1")], [
            _prediction(PredictionStatus.CORRECT, "P-204", task_id) for task_id in ids
        ])


def test_scorer_preserves_explicit_abstention():
    assert score_prediction(_package(), _prediction(PredictionStatus.ABSTAINED)).status is PredictionStatus.ABSTAINED
