"""Evaluation package."""

from .analysis import FailureCase, category_counts, collect_failures
from .metrics import ModelMetrics, Rate, compute_metrics, rate, wilson_interval
from .runner import EvaluationRun, ModelRun, read_run, run_evaluation, write_run
from .scorer import score_prediction

__all__ = [
    "FailureCase",
    "category_counts",
    "collect_failures",
    "ModelMetrics",
    "Rate",
    "compute_metrics",
    "rate",
    "wilson_interval",
    "EvaluationRun",
    "ModelRun",
    "read_run",
    "run_evaluation",
    "write_run",
    "score_prediction",
]
