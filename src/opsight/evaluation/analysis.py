"""Failure analysis.

Classifies each incorrect prediction into a failure category using the task's family and
the evidence it depends on.  The classification is derived from the task metadata, not from
a model's own explanation, so it cannot be self-serving.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..schemas import Family, Prediction, PredictionStatus, TaskPackage

FAMILY_TO_CATEGORY: dict[Family, str] = {
    Family.OCR_IDENTIFICATION: "OCR failure",
    Family.THRESHOLD_REASONING: "Threshold reasoning error",
    Family.CHART_TREND: "Chart interpretation error",
    Family.CROSS_PANEL: "Multi-panel reasoning error",
    Family.SPATIAL_LAYOUT: "Spatial reasoning error",
    Family.ANOMALY_DETECTION: "Inconsistency detection error",
}


@dataclass(frozen=True)
class FailureCase:
    task_id: str
    model: str
    category: str
    question: str
    correct_answer: str
    predicted_answer: str | None
    status: str
    image_path: str
    evidence: list[dict]
    family: str
    difficulty: str
    layout: str
    resolution: str

    def as_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "model": self.model,
            "category": self.category,
            "question": self.question,
            "correct_answer": self.correct_answer,
            "predicted_answer": self.predicted_answer,
            "status": self.status,
            "image_path": self.image_path,
            "evidence": self.evidence,
            "family": self.family,
            "difficulty": self.difficulty,
            "layout": self.layout,
            "resolution": self.resolution,
        }


def classify(package: TaskPackage, prediction: Prediction) -> str:
    if prediction.status is PredictionStatus.UNPARSEABLE:
        return "Output formatting error"
    if prediction.status in (PredictionStatus.TIMEOUT, PredictionStatus.PROVIDER_ERROR):
        return "Infrastructure failure (not a model error)"
    if prediction.status is PredictionStatus.UNSUPPORTED:
        return "Unsupported by adapter (not a model error)"
    return FAMILY_TO_CATEGORY.get(package.task.family, "Unclassified")


def collect_failures(
    packages: list[TaskPackage],
    predictions: list[Prediction],
    model: str,
    *,
    limit: int | None = None,
) -> list[FailureCase]:
    by_task = {package.task.task_id: package for package in packages}
    cases: list[FailureCase] = []
    for prediction in predictions:
        if prediction.status is PredictionStatus.CORRECT:
            continue
        package = by_task.get(prediction.task_id)
        if package is None:
            continue
        cases.append(
            FailureCase(
                task_id=prediction.task_id,
                model=model,
                category=classify(package, prediction),
                question=package.task.question,
                correct_answer=package.ground_truth.correct_answer,
                predicted_answer=prediction.predicted_answer,
                status=prediction.status.value,
                image_path=package.task.image_path,
                evidence=[region.model_dump(mode="json") for region in package.evidence.evidence_regions],
                family=package.task.family.value,
                difficulty=package.task.difficulty.value,
                layout=package.task.layout.value,
                resolution=package.task.resolution.label,
            )
        )
    if limit is not None:
        cases = cases[:limit]
    return cases


def category_counts(cases: list[FailureCase]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for case in cases:
        counts[case.category] = counts.get(case.category, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: kv[1], reverse=True))
