"""Reporting package."""

from .charts import (
    accuracy_by_group,
    failure_categories,
    latency_chart,
    model_comparison,
    status_breakdown,
)
from .html_report import build_report, write_json_report

__all__ = [
    "accuracy_by_group",
    "failure_categories",
    "latency_chart",
    "model_comparison",
    "status_breakdown",
    "build_report",
    "write_json_report",
]
