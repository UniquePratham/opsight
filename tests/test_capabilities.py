"""Capability declarations and prediction-state accounting.

These tests pin the two claims that make the evaluation scientifically defensible:

1. A model's declared input mode matches what it actually receives.
2. A model with low answer coverage cannot look competitive on accuracy alone.
"""

from __future__ import annotations

import pytest

from opsight.adapters.capabilities import (
    GEMINI,
    MIRAGE_DECISION,
    MIRAGE_OCR,
    MIRAGE_PERCEPTION,
    MOCK,
    OPENAI_COMPATIBLE,
    ModelCapabilities,
    capabilities_for,
)
from opsight.evaluation.metrics import compute_metrics
from opsight.schemas import (
    AnswerType,
    Complexity,
    Difficulty,
    ExperimentKind,
    Family,
    InputMode,
    Layout,
    Prediction,
    PredictionStatus,
    Resolution,
    Task,
    Theme,
)


# --------------------------------------------------------------------------------------
# Capability declarations
# --------------------------------------------------------------------------------------
def test_mirage_is_not_declared_question_conditioned():
    """The probe showed question= and prompt= leave Mirage's output byte-identical."""
    assert MIRAGE_DECISION.supports_question_conditioning is False
    assert MIRAGE_DECISION.input_mode is InputMode.CONSTRAINED_DECISION
    assert MIRAGE_DECISION.experiment_kind is ExperimentKind.OPTION_DISCRIMINATION


def test_mirage_ocr_is_a_separate_experiment():
    assert MIRAGE_OCR.input_mode is InputMode.OCR_ONLY
    assert MIRAGE_OCR.experiment_kind is ExperimentKind.OCR
    # OCR must never be comparable with a reasoning experiment.
    assert MIRAGE_OCR.experiment_kind is not MIRAGE_DECISION.experiment_kind


def test_frontier_adapters_are_question_conditioned():
    for capabilities in (OPENAI_COMPATIBLE, GEMINI):
        assert capabilities.supports_question_conditioning is True
        assert capabilities.input_mode is InputMode.QUESTION_CONDITIONED
        assert capabilities.experiment_kind is ExperimentKind.VISUAL_REASONING


def test_every_declaration_records_its_evidence():
    """A capability claim without provenance is a guess."""
    for capabilities in (
        MIRAGE_DECISION,
        MIRAGE_OCR,
        MIRAGE_PERCEPTION,
        OPENAI_COMPATIBLE,
        GEMINI,
        MOCK,
    ):
        assert capabilities.verified_against, f"{capabilities.model_id} has no provenance"


def test_incoherent_declaration_is_rejected():
    """A model cannot be question-conditioned without accepting an image and options."""
    with pytest.raises(ValueError, match="question conditioning requires image input"):
        ModelCapabilities(
            model_id="x",
            provider="x",
            supports_image_input=False,
            supports_question_conditioning=True,
            supports_options=True,
        )

    with pytest.raises(ValueError, match="question conditioning requires option support"):
        ModelCapabilities(
            model_id="x",
            provider="x",
            supports_image_input=True,
            supports_question_conditioning=True,
            supports_options=False,
        )


def test_visual_reasoning_requires_question_conditioning():
    """Declaring a reasoning experiment without question conditioning is a category error."""
    with pytest.raises(ValueError, match="requires question conditioning"):
        ModelCapabilities(
            model_id="x",
            provider="x",
            supports_image_input=True,
            supports_question_conditioning=False,
            supports_options=True,
            input_mode=InputMode.CONSTRAINED_DECISION,
            experiment_kind=ExperimentKind.VISUAL_REASONING,
        )


def test_capabilities_lookup_by_provider_and_mode():
    assert capabilities_for("mirage") is MIRAGE_DECISION
    assert capabilities_for("mirage", "ocr") is MIRAGE_OCR
    assert capabilities_for("mirage", "perception") is MIRAGE_PERCEPTION
    assert capabilities_for("openai_compatible") is OPENAI_COMPATIBLE
    with pytest.raises(KeyError):
        capabilities_for("nonexistent")


# --------------------------------------------------------------------------------------
# Coverage versus accuracy
# --------------------------------------------------------------------------------------
def _task(task_id: str, family: Family = Family.OCR_IDENTIFICATION) -> Task:
    return Task(
        task_id=task_id,
        scenario_id="OPS-0001",
        family=family,
        template="exact_reading",
        question="What is the reading?",
        options=["A", "B", "C", "D"],
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=Difficulty.EASY,
        image_path="image.png",
        layout=Layout.GRID,
        theme=Theme.DARK,
        complexity=Complexity.SIMPLE,
        resolution=Resolution(width=1600, height=900),
    )


def _package(task_id: str, answer: str = "A"):
    from opsight.schemas import EvidenceDocument, GroundTruth, RenderManifest, TaskManifest, TaskPackage

    task = _task(task_id)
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
            template="exact_reading",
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


def test_low_coverage_model_cannot_look_competitive():
    """A model answering 3 of 100 correctly has 100% accuracy and 3% coverage.

    Reporting only accuracy would rank it above a model that answered all 100 at 60%.
    The coverage and exact-match figures are what prevent that.
    """
    packages = [_package(f"T{i:03d}") for i in range(100)]
    predictions = [
        Prediction(task_id=f"T{i:03d}", model="sparse", status=PredictionStatus.CORRECT, predicted_answer="A")
        for i in range(3)
    ] + [
        Prediction(task_id=f"T{i:03d}", model="sparse", status=PredictionStatus.ABSTAINED)
        for i in range(3, 100)
    ]

    metrics = compute_metrics("sparse", packages, predictions)

    assert metrics.accuracy.value == 1.0
    assert metrics.accuracy.n == 3
    assert metrics.coverage.value == pytest.approx(0.03)
    assert metrics.exact_match_rate.value == pytest.approx(0.03)
    assert metrics.abstention_rate.value == pytest.approx(0.97)


def test_statuses_are_never_merged():
    """Every status is counted in its own bucket."""
    packages = [_package(f"T{i:03d}") for i in range(7)]
    statuses = [
        PredictionStatus.CORRECT,
        PredictionStatus.INCORRECT,
        PredictionStatus.ABSTAINED,
        PredictionStatus.UNPARSEABLE,
        PredictionStatus.TIMEOUT,
        PredictionStatus.PROVIDER_ERROR,
        PredictionStatus.UNSUPPORTED,
    ]
    predictions = [
        Prediction(task_id=f"T{i:03d}", model="m", status=status, predicted_answer="A" if status in (PredictionStatus.CORRECT, PredictionStatus.INCORRECT) else None)
        for i, status in enumerate(statuses)
    ]

    metrics = compute_metrics("m", packages, predictions)

    assert metrics.status_counts == {status.value: 1 for status in statuses}
    assert metrics.scorable == 2
    assert metrics.timeout_rate.value == pytest.approx(1 / 7)
    assert metrics.provider_error_rate.value == pytest.approx(1 / 7)
    assert metrics.abstention_rate.value == pytest.approx(1 / 7)
    assert metrics.invalid_output_rate.value == pytest.approx(1 / 7)


def test_infrastructure_failure_is_not_a_model_error():
    """A timeout is a harness failure, not a wrong visual interpretation."""
    prediction = Prediction(task_id="T001", model="m", status=PredictionStatus.TIMEOUT)
    assert prediction.is_infrastructure_failure is True
    assert prediction.is_scorable is False

    abstained = Prediction(task_id="T001", model="m", status=PredictionStatus.ABSTAINED)
    # An abstention is a model decision, not an infrastructure failure.
    assert abstained.is_infrastructure_failure is False
    assert abstained.is_scorable is False


def test_metrics_record_the_input_mode():
    """A report must be able to state what the model received."""
    packages = [_package("T001")]
    predictions = [
        Prediction(task_id="T001", model="m", status=PredictionStatus.CORRECT, predicted_answer="A")
    ]
    metrics = compute_metrics(
        "m",
        packages,
        predictions,
        input_mode=InputMode.CONSTRAINED_DECISION.value,
        experiment_kind=ExperimentKind.OPTION_DISCRIMINATION.value,
    )
    payload = metrics.as_dict()
    assert payload["input_mode"] == "constrained_decision"
    assert payload["experiment_kind"] == "option_discrimination"
    assert payload["coverage"]["value"] == 1.0
    assert payload["exact_match_rate"]["value"] == 1.0
