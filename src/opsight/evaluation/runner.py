"""Evaluation runner.

Runs every configured adapter over every task, scores the results and writes a run record.
A model whose credentials are absent is recorded as ``skipped`` with an explanation, never
as a zero score.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..adapters.base import VisionModelAdapter
from ..config import get_logger
from ..schemas import ModelMetadata, Prediction, PredictionStatus, TaskPackage
from .metrics import ModelMetrics, compute_metrics
from .scorer import score_prediction

logger = get_logger("evaluation.runner")


@dataclass
class ModelRun:
    metadata: ModelMetadata
    predictions: list[Prediction]
    metrics: ModelMetrics
    skipped: bool = False
    skip_reason: str | None = None
    duration_s: float = 0.0
    not_run: bool = False
    """The model was configured but could not be evaluated (no credentials).

    Distinct from ``skipped``: a skipped model was never requested, a ``not_run`` model was
    requested and could not run. Neither is ever scored as zero.
    """

    def as_dict(self) -> dict:
        return {
            "metadata": self.metadata.model_dump(mode="json"),
            "skipped": self.skipped,
            "not_run": self.not_run,
            "skip_reason": self.skip_reason,
            "duration_s": self.duration_s,
            "metrics": self.metrics.as_dict(),
            "predictions": [p.model_dump(mode="json") for p in self.predictions],
        }


@dataclass
class EvaluationRun:
    run_id: str
    dataset: str
    task_count: int
    models: list[ModelRun] = field(default_factory=list)
    started_at: str = ""
    finished_at: str = ""

    def as_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "dataset": self.dataset,
            "task_count": self.task_count,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "models": [model.as_dict() for model in self.models],
        }


def run_evaluation(
    packages: list[TaskPackage],
    adapters: list[VisionModelAdapter],
    *,
    run_id: str | None = None,
    dataset: str = "",
    progress: callable | None = None,
) -> EvaluationRun:
    run = EvaluationRun(
        run_id=run_id or time.strftime("run-%Y%m%d-%H%M%S"),
        dataset=dataset,
        task_count=len(packages),
        started_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
    )

    for adapter in adapters:
        metadata = adapter.get_metadata()
        if not adapter.available:
            logger.warning("model %s is unavailable; recording as not_run", metadata.name)
            run.models.append(
                ModelRun(
                    metadata=metadata,
                    predictions=[],
                    metrics=ModelMetrics(
                        model=metadata.name,
                        total_tasks=len(packages),
                        input_mode=(metadata.capabilities or {}).get("input_mode"),
                        experiment_kind=(metadata.capabilities or {}).get("experiment_kind"),
                    ),
                    skipped=True,
                    not_run=True,
                    skip_reason=_skip_reason(metadata),
                )
            )
            continue

        started = time.perf_counter()
        predictions: list[Prediction] = []
        try:
            adapter.initialize()
        except Exception as exc:
            logger.error("model %s failed to initialise: %s", metadata.name, exc)
            run.models.append(
                ModelRun(
                    metadata=metadata,
                    predictions=[],
                    metrics=ModelMetrics(
                        model=metadata.name,
                        total_tasks=len(packages),
                        input_mode=(metadata.capabilities or {}).get("input_mode"),
                        experiment_kind=(metadata.capabilities or {}).get("experiment_kind"),
                    ),
                    skipped=True,
                    not_run=True,
                    skip_reason=f"initialisation failed: {exc}",
                )
            )
            continue

        try:
            for index, package in enumerate(packages):
                prediction = adapter.predict(Path(package.task.image_path), package.task)
                predictions.append(score_prediction(package, prediction))
                if progress is not None:
                    progress(metadata.name, index + 1, len(packages))
        finally:
            adapter.close()

        metrics = compute_metrics(
            metadata.name,
            packages,
            predictions,
            input_mode=(metadata.capabilities or {}).get("input_mode"),
            experiment_kind=(metadata.capabilities or {}).get("experiment_kind"),
        )
        run.models.append(
            ModelRun(
                metadata=metadata,
                predictions=predictions,
                metrics=metrics,
                duration_s=time.perf_counter() - started,
            )
        )
        logger.info(
            "model %s: %d/%d correct of %d scorable",
            metadata.name,
            metrics.correct,
            metrics.scorable,
            len(packages),
        )

    run.finished_at = time.strftime("%Y-%m-%dT%H:%M:%S")
    return run


def _skip_reason(metadata: ModelMetadata) -> str:
    if metadata.provider == "mirage":
        return (
            "cactus-compute is not installed or the Mirage weights are unavailable. "
            "Install with: pip install -U cactus-compute"
        )
    if metadata.provider == "openai_compatible":
        return "OPENAI_API_KEY and OPENAI_MODEL are not both set. See .env.example."
    if metadata.provider == "gemini":
        return "GEMINI_API_KEY and GEMINI_MODEL are not both set. See .env.example."
    return "adapter reported itself unavailable"

def write_run(run: EvaluationRun, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "run.json"
    path.write_text(json.dumps(run.as_dict(), indent=2), encoding="utf-8")
    return path


def read_run(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
