"""Metrics with explicit sample counts and Wilson confidence intervals.

Every metric reports ``n`` alongside its value.  A metric computed from three tasks is
labelled as such rather than presented as a result, and no metric is computed from zero
scorable predictions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..schemas import Prediction, PredictionStatus, TaskPackage


@dataclass(frozen=True)
class Rate:
    """A proportion with its sample size and Wilson score interval."""

    successes: int
    n: int
    low: float | None = None
    high: float | None = None

    @property
    def value(self) -> float | None:
        return self.successes / self.n if self.n else None

    def as_dict(self) -> dict:
        return {
            "value": self.value,
            "successes": self.successes,
            "n": self.n,
            "ci_low": self.low,
            "ci_high": self.high,
        }


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """Wilson score interval for a binomial proportion.

    Chosen over the normal approximation because it stays inside [0, 1] and behaves
    sensibly for small n, which is the common case in a hackathon-sized benchmark.
    """
    if n == 0:
        return None, None
    p = successes / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def rate(successes: int, n: int) -> Rate:
    low, high = wilson_interval(successes, n)
    return Rate(successes=successes, n=n, low=low, high=high)


@dataclass
class ModelMetrics:
    model: str
    total_tasks: int = 0
    attempted: int = 0
    recorded: int = 0
    scorable: int = 0
    correct: int = 0
    excluded: int = 0
    status_counts: dict[str, int] = field(default_factory=dict)
    latencies_ms: list[float] = field(default_factory=list)
    costs_usd: list[float] = field(default_factory=list)
    by_family: dict[str, list[bool]] = field(default_factory=dict)
    by_difficulty: dict[str, list[bool]] = field(default_factory=dict)
    by_layout: dict[str, list[bool]] = field(default_factory=dict)
    by_resolution: dict[str, list[bool]] = field(default_factory=dict)
    by_complexity: dict[str, list[bool]] = field(default_factory=dict)
    by_cross_panel: dict[str, list[bool]] = field(default_factory=dict)
    confusion: dict[str, dict[str, int]] = field(default_factory=dict)
    input_mode: str | None = None
    experiment_kind: str | None = None

    @property
    def accuracy(self) -> Rate:
        """Accuracy among scorable predictions.

        This is the headline figure, and it is deliberately *not* the only one. A model that
        answers 6 of 120 tasks and gets 3 right has 50% accuracy and 5% coverage; reporting
        only the first would make it look competitive with a model that answered all 120.
        """
        return rate(self.correct, self.scorable)

    @property
    def coverage(self) -> Rate:
        """Share of all attempts that produced a scorable answer.

        The denominator is every attempt, so this is the figure that exposes a model which
        abstains its way to a high accuracy.
        """
        return rate(self.scorable, self.total_tasks)

    @property
    def exact_match_rate(self) -> Rate:
        """Correct answers as a share of *all* attempts, not just scorable ones.

        This is the honest end-to-end figure: an abstention counts against it, because from
        a user's perspective an abstention is not a correct answer.
        """
        return rate(self.correct, self.total_tasks)

    @property
    def parse_rate(self) -> Rate:
        """Valid decisions, including explicit abstention, per attempted prediction."""
        return rate(self.scorable + self.status_counts.get("abstained", 0), self.attempted)

    @property
    def abstention_rate(self) -> Rate:
        return rate(self.status_counts.get(PredictionStatus.ABSTAINED.value, 0), self.total_tasks)

    @property
    def invalid_output_rate(self) -> Rate:
        invalid = self.status_counts.get(PredictionStatus.UNPARSEABLE.value, 0)
        return rate(invalid, self.total_tasks)

    @property
    def failure_rate(self) -> Rate:
        failures = sum(
            self.status_counts.get(status.value, 0)
            for status in (PredictionStatus.TIMEOUT, PredictionStatus.PROVIDER_ERROR)
        )
        return rate(failures, self.total_tasks)

    @property
    def timeout_rate(self) -> Rate:
        return rate(self.status_counts.get(PredictionStatus.TIMEOUT.value, 0), self.total_tasks)

    @property
    def provider_error_rate(self) -> Rate:
        return rate(self.status_counts.get(PredictionStatus.PROVIDER_ERROR.value, 0), self.total_tasks)

    @property
    def unsupported_rate(self) -> Rate:
        return rate(self.status_counts.get(PredictionStatus.UNSUPPORTED.value, 0), self.total_tasks)

    def latency_stats(self) -> dict:
        if not self.latencies_ms:
            return {"n": 0, "mean_ms": None, "median_ms": None, "p95_ms": None}
        values = np.array(self.latencies_ms, dtype=float)
        return {
            "n": len(values),
            "mean_ms": float(values.mean()),
            "median_ms": float(np.median(values)),
            "p95_ms": float(np.percentile(values, 95)),
        }

    def cost_stats(self) -> dict:
        if not self.costs_usd:
            return {"n": 0, "total_usd": None, "mean_usd": None}
        values = np.array(self.costs_usd, dtype=float)
        return {"n": len(values), "total_usd": float(values.sum()), "mean_usd": float(values.mean())}

    def as_dict(self) -> dict:
        return {
            "model": self.model,
            "input_mode": self.input_mode,
            "experiment_kind": self.experiment_kind,
            "total_tasks": self.total_tasks,
            "requested": self.total_tasks,
            "attempted": self.attempted,
            "recorded": self.recorded,
            "excluded": self.excluded,
            "not_attempted": self.total_tasks - self.attempted,
            "successful_predictions": self.scorable,
            "incorrect": self.scorable - self.correct,
            "scorable": self.scorable,
            "correct": self.correct,
            "accuracy": self.accuracy.as_dict(),
            "coverage": self.coverage.as_dict(),
            "exact_match_rate": self.exact_match_rate.as_dict(),
            "parse_rate": self.parse_rate.as_dict(),
            "response_validity": self.parse_rate.as_dict(),
            "abstention_rate": self.abstention_rate.as_dict(),
            "invalid_output_rate": self.invalid_output_rate.as_dict(),
            "failure_rate": self.failure_rate.as_dict(),
            "timeout_rate": self.timeout_rate.as_dict(),
            "provider_error_rate": self.provider_error_rate.as_dict(),
            "unsupported_rate": self.unsupported_rate.as_dict(),
            "status_counts": dict(self.status_counts),
            "latency": self.latency_stats(),
            "cost": self.cost_stats(),
            "by_family": {k: rate(sum(v), len(v)).as_dict() for k, v in sorted(self.by_family.items())},
            "by_difficulty": {k: rate(sum(v), len(v)).as_dict() for k, v in sorted(self.by_difficulty.items())},
            "by_layout": {k: rate(sum(v), len(v)).as_dict() for k, v in sorted(self.by_layout.items())},
            "by_resolution": {k: rate(sum(v), len(v)).as_dict() for k, v in sorted(self.by_resolution.items())},
            "by_complexity": {k: rate(sum(v), len(v)).as_dict() for k, v in sorted(self.by_complexity.items())},
            "by_cross_panel": {k: rate(sum(v), len(v)).as_dict() for k, v in sorted(self.by_cross_panel.items())},
            "confusion": self.confusion,
        }


def compute_metrics(
    model: str,
    packages: list[TaskPackage],
    predictions: list[Prediction],
    *,
    input_mode: str | None = None,
    experiment_kind: str | None = None,
    excluded: set[str] | None = None,
) -> ModelMetrics:
    """Aggregate predictions into metrics, keyed by the task they belong to.

    ``excluded`` names tasks the validation audit rejected. They are removed from every
    denominator before aggregation, so a generated task that failed validation can never
    contribute to accuracy, coverage or a per-family rate. The exclusion is counted and
    reported rather than silently dropped.
    """
    excluded = excluded or set()
    by_task = {package.task.task_id: package for package in packages}
    if len(by_task) != len(packages):
        raise ValueError("duplicate requested task IDs")
    unknown = excluded - set(by_task)
    if unknown:
        raise ValueError(f"excluded tasks are not in the requested set: {sorted(unknown)[:3]}")
    seen: set[str] = set()
    for prediction in predictions:
        if prediction.task_id not in by_task:
            raise ValueError(f"unknown prediction task {prediction.task_id}")
        if prediction.task_id in seen:
            raise ValueError(f"duplicate prediction task {prediction.task_id}")
        if prediction.model != model:
            raise ValueError(f"prediction model {prediction.model!r} differs from {model!r}")
        seen.add(prediction.task_id)
    modes = {p.input_mode.value for p in predictions if p.input_mode is not None}
    if len(modes) > 1 or (modes and input_mode is not None and input_mode not in modes):
        raise ValueError("mixed prediction input modes")
    input_mode = input_mode or next(iter(modes), None)
    kinds = {p.metadata["experiment_kind"] for p in predictions if p.metadata.get("experiment_kind")}
    if len(kinds) > 1 or (kinds and experiment_kind is not None and experiment_kind not in kinds):
        raise ValueError("mixed experiment kinds")
    experiment_kind = experiment_kind or next(iter(kinds), None)
    metrics = ModelMetrics(
        model=model,
        total_tasks=len(packages) - len(excluded),
        recorded=len(predictions),
        attempted=sum(
            p.status not in (PredictionStatus.UNSUPPORTED, PredictionStatus.SKIPPED)
            and p.task_id not in excluded
            for p in predictions
        ),
        excluded=len(excluded),
        input_mode=input_mode,
        experiment_kind=experiment_kind,
    )

    for prediction in predictions:
        package = by_task[prediction.task_id]
        if prediction.task_id in excluded:
            metrics.status_counts["excluded"] = metrics.status_counts.get("excluded", 0) + 1
            continue
        status = prediction.status.value
        metrics.status_counts[status] = metrics.status_counts.get(status, 0) + 1

        if prediction.latency_ms is not None:
            metrics.latencies_ms.append(prediction.latency_ms)
        if prediction.cost_usd is not None:
            metrics.costs_usd.append(prediction.cost_usd)

        if prediction.status not in (PredictionStatus.CORRECT, PredictionStatus.INCORRECT):
            continue

        correct = prediction.status is PredictionStatus.CORRECT
        metrics.scorable += 1
        metrics.correct += int(correct)

        task = package.task
        metrics.by_family.setdefault(task.family.value, []).append(correct)
        metrics.by_difficulty.setdefault(task.difficulty.value, []).append(correct)
        metrics.by_layout.setdefault(task.layout.value, []).append(correct)
        metrics.by_resolution.setdefault(task.resolution.label, []).append(correct)
        metrics.by_complexity.setdefault(task.complexity.value, []).append(correct)
        metrics.by_cross_panel.setdefault("cross_panel" if task.requires_cross_panel else "single_panel", []).append(correct)

        expected = package.ground_truth.correct_answer
        predicted = prediction.predicted_answer or ""
        metrics.confusion.setdefault(expected, {})
        metrics.confusion[expected][predicted] = metrics.confusion[expected].get(predicted, 0) + 1

    return metrics
