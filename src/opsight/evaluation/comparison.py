"""Comparative statistics and error taxonomy.

Two models can only be compared on the tasks *both* answered. Comparing a model that
answered 39 tasks against one that answered 6, on their own accuracies, is a category error:
the two figures are computed over different populations.

This module provides:

* **Paired comparison** — restrict both models to the intersection of their scorable task
  sets, then compare on that common subset.
* **McNemar's test** — the correct test for paired binary outcomes. It uses only the
  discordant pairs (one model right, the other wrong), which is exactly the information a
  paired design provides.
* **Bootstrap confidence interval** for the accuracy difference, which makes no normal
  approximation and behaves sensibly at small n.
* **Error taxonomy** — classify a wrong answer by what kind of mistake it was, so a report
  can say *how* a model fails rather than only how often.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from enum import Enum

from ..schemas import Family, Prediction, PredictionStatus, TaskPackage


class ErrorCategory(str, Enum):
    """What kind of mistake a wrong answer was.

    Classification is heuristic and is recorded as such. Where the evidence does not support
    a confident category, ``UNCERTAIN`` is used rather than guessing.
    """

    OCR_FAILURE = "ocr_failure"
    EQUIPMENT_IDENTIFICATION = "equipment_identification"
    WRONG_ASSOCIATION = "wrong_association"
    THRESHOLD_REASONING = "threshold_reasoning"
    CHART_INTERPRETATION = "chart_interpretation"
    SPATIAL_REASONING = "spatial_reasoning"
    CROSS_PANEL_REASONING = "cross_panel_reasoning"
    DISTRACTOR_CONFUSION = "distractor_confusion"
    ANOMALY_RECOGNITION = "anomaly_recognition"
    INVALID_OUTPUT = "invalid_output"
    UNCERTAIN = "uncertain"


# Which error categories are plausible for each family. A wrong answer in a chart question
# is a chart-interpretation failure before it is anything else.
_FAMILY_CATEGORY: dict[Family, ErrorCategory] = {
    Family.OCR_IDENTIFICATION: ErrorCategory.OCR_FAILURE,
    Family.THRESHOLD_REASONING: ErrorCategory.THRESHOLD_REASONING,
    Family.CHART_TREND: ErrorCategory.CHART_INTERPRETATION,
    Family.CROSS_PANEL: ErrorCategory.CROSS_PANEL_REASONING,
    Family.SPATIAL_LAYOUT: ErrorCategory.SPATIAL_REASONING,
    Family.ANOMALY_DETECTION: ErrorCategory.ANOMALY_RECOGNITION,
}


def classify_error(
    package: TaskPackage,
    prediction: Prediction,
) -> ErrorCategory:
    """Classify a non-correct prediction.

    The family gives the primary category. Two refinements are applied where the evidence
    supports them:

    * A non-scorable status is an invalid-output failure, not a reasoning failure.
    * A wrong answer that is another option from the same field, differing only in its
      numeric part, is distractor confusion rather than a reasoning failure.
    """
    if prediction.status is not PredictionStatus.INCORRECT:
        return ErrorCategory.INVALID_OUTPUT

    family = package.task.family
    primary = _FAMILY_CATEGORY.get(family, ErrorCategory.UNCERTAIN)

    predicted = (prediction.predicted_answer or "").strip()
    correct = package.ground_truth.correct_answer.strip()

    # Distractor confusion: the answer is a real value from the same field, close to the
    # correct one. That is a discrimination failure, not a reasoning failure.
    if predicted and correct and predicted != correct:
        if _same_field(predicted, correct) and _close(predicted, correct):
            return ErrorCategory.DISTRACTOR_CONFUSION

    return primary


def _same_field(a: str, b: str) -> bool:
    """Whether two answers look like values of the same kind."""
    a_digits = any(ch.isdigit() for ch in a)
    b_digits = any(ch.isdigit() for ch in b)
    return a_digits == b_digits


def _close(a: str, b: str, tolerance: float = 0.25) -> bool:
    """Whether two numeric answers are within a relative tolerance."""
    try:
        left, right = float(a), float(b)
    except ValueError:
        return False
    if right == 0:
        return abs(left) < tolerance
    return abs(left - right) / abs(right) <= tolerance


def error_distribution(
    packages: list[TaskPackage],
    predictions: list[Prediction],
) -> dict[str, int]:
    """Count every non-correct prediction by category."""
    by_task = {p.task.task_id: p for p in packages}
    counts: dict[str, int] = {}
    for prediction in predictions:
        if prediction.status is PredictionStatus.CORRECT:
            continue
        package = by_task.get(prediction.task_id)
        if package is None:
            continue
        category = classify_error(package, prediction)
        counts[category.value] = counts.get(category.value, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


# --------------------------------------------------------------------------------------
# Paired comparison
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class PairedComparison:
    """Two models compared on the tasks both answered."""

    model_a: str
    model_b: str
    common_tasks: int
    a_correct: int
    b_correct: int
    both_correct: int
    both_wrong: int
    a_only: int
    b_only: int
    mcnemar_chi2: float
    mcnemar_p: float
    difference: float
    ci_low: float | None
    ci_high: float | None

    @property
    def comparable(self) -> bool:
        """Whether the common subset is large enough to say anything."""
        return self.common_tasks >= 10

    def as_dict(self) -> dict:
        return {
            "model_a": self.model_a,
            "model_b": self.model_b,
            "common_tasks": self.common_tasks,
            "a_correct": self.a_correct,
            "b_correct": self.b_correct,
            "both_correct": self.both_correct,
            "both_wrong": self.both_wrong,
            "a_only": self.a_only,
            "b_only": self.b_only,
            "mcnemar_chi2": round(self.mcnemar_chi2, 4),
            "mcnemar_p": round(self.mcnemar_p, 4),
            "difference": round(self.difference, 4),
            "ci_low": None if self.ci_low is None else round(self.ci_low, 4),
            "ci_high": None if self.ci_high is None else round(self.ci_high, 4),
            "comparable": self.comparable,
        }


def _mcnemar(a_only: int, b_only: int) -> tuple[float, float]:
    """McNemar's test with the continuity correction.

    Uses only the discordant pairs, which is the whole point of a paired design: the
    concordant pairs carry no information about which model is better.
    """
    if a_only + b_only == 0:
        return 0.0, 1.0
    chi2 = (abs(a_only - b_only) - 1) ** 2 / (a_only + b_only)
    chi2 = max(0.0, chi2)
    # Survival function of chi-square with 1 degree of freedom.
    p = math.erfc(math.sqrt(chi2 / 2))
    return chi2, p


def _bootstrap_difference(
    pairs: list[tuple[bool, bool]],
    *,
    iterations: int = 2000,
    seed: int = 42,
) -> tuple[float, float | None, float | None]:
    """Bootstrap CI for the accuracy difference, resampling the paired outcomes."""
    if not pairs:
        return 0.0, None, None
    rng = random.Random(seed)
    n = len(pairs)
    differences: list[float] = []
    for _ in range(iterations):
        sample = [pairs[rng.randrange(n)] for _ in range(n)]
        a = sum(1 for x, _ in sample if x) / n
        b = sum(1 for _, y in sample if y) / n
        differences.append(a - b)
    differences.sort()
    low = differences[int(0.025 * iterations)]
    high = differences[int(0.975 * iterations) - 1]
    observed = sum(1 for x, _ in pairs if x) / n - sum(1 for _, y in pairs if y) / n
    return observed, low, high


def compare_paired(
    model_a: str,
    model_b: str,
    packages: list[TaskPackage],
    predictions_a: list[Prediction],
    predictions_b: list[Prediction],
    *,
    bootstrap_iterations: int = 2000,
) -> PairedComparison:
    """Compare two models on the intersection of their scorable task sets.

    Restricting to the intersection is what makes the comparison valid. A model that
    answered 39 tasks and one that answered 6 have only 6 tasks in common, and the honest
    statement is that the comparison rests on 6 tasks — not that one is 12 points better.
    """
    by_task = {p.task.task_id: p for p in packages}

    def scorable(predictions: list[Prediction]) -> dict[str, bool]:
        return {
            p.task_id: p.status is PredictionStatus.CORRECT
            for p in predictions
            if p.status in (PredictionStatus.CORRECT, PredictionStatus.INCORRECT)
            and p.task_id in by_task
        }

    a = scorable(predictions_a)
    b = scorable(predictions_b)
    common = sorted(set(a) & set(b))

    pairs = [(a[task_id], b[task_id]) for task_id in common]
    both_correct = sum(1 for x, y in pairs if x and y)
    both_wrong = sum(1 for x, y in pairs if not x and not y)
    a_only = sum(1 for x, y in pairs if x and not y)
    b_only = sum(1 for x, y in pairs if not x and y)

    chi2, p_value = _mcnemar(a_only, b_only)
    difference, low, high = _bootstrap_difference(pairs, iterations=bootstrap_iterations)

    return PairedComparison(
        model_a=model_a,
        model_b=model_b,
        common_tasks=len(common),
        a_correct=sum(1 for x, _ in pairs if x),
        b_correct=sum(1 for _, y in pairs if y),
        both_correct=both_correct,
        both_wrong=both_wrong,
        a_only=a_only,
        b_only=b_only,
        mcnemar_chi2=chi2,
        mcnemar_p=p_value,
        difference=difference,
        ci_low=low,
        ci_high=high,
    )


def comparable_groups(
    models: list[dict],
) -> dict[str, list[str]]:
    """Group models by experiment kind, so only like is compared with like.

    A perception-only run and a question-conditioned run answer different questions. Putting
    them in one ranking would be a category error, so they are separated here and the report
    presents each group on its own.
    """
    groups: dict[str, list[str]] = {}
    for model in models:
        kind = (model.get("metrics") or {}).get("experiment_kind") or "unclassified"
        groups.setdefault(kind, []).append(model.get("model") or model.get("name") or "?")
    return groups
