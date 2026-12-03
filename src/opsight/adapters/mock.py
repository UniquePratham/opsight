"""A deterministic mock adapter for tests and offline demonstrations.

It never calls a network or loads a model.  ``strategy`` selects the behaviour so the
scorer's status taxonomy can be exercised without a paid API.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..schemas import ModelMetadata, Prediction, PredictionStatus, Task
from .base import AdapterConfig, VisionModelAdapter
from .capabilities import MOCK, ModelCapabilities


class MockAdapter(VisionModelAdapter):
    """Deterministic adapter with a configurable failure mode."""

    def __init__(self, config: AdapterConfig, strategy: str = "correct", correct_answers: dict[str, str] | None = None) -> None:
        super().__init__(config)
        self.strategy = strategy
        self.correct_answers = correct_answers or {}

    def get_metadata(self) -> ModelMetadata:
        capabilities = self.get_capabilities()
        return ModelMetadata(
            name=self.config.name,
            provider="mock",
            model_id="mock",
            supports_question_conditioning=True,
            notes=f"Deterministic mock adapter, strategy={self.strategy}",
            capabilities=capabilities.as_dict(),
        )

    def get_capabilities(self) -> ModelCapabilities:
        return MOCK

    def predict(self, image_path: Path, task: Task) -> Prediction:
        if self.strategy == "timeout":
            return self._timeout(task, "mock timeout", 1000.0)
        if self.strategy == "provider_error":
            return self._provider_error(task, "mock provider error", 10.0)
        if self.strategy == "unparseable":
            return self._unparseable(task, "not json at all", "mock unparseable", 10.0)
        if self.strategy == "unsupported":
            return self._unsupported(task, "mock unsupported")

        if self.strategy == "correct":
            answer = self.correct_answers.get(task.task_id, task.options[0])
        elif self.strategy == "incorrect":
            answer = next((o for o in task.options if o != self.correct_answers.get(task.task_id)), task.options[-1])
        elif self.strategy == "random":
            answer = task.options[hash(task.task_id) % len(task.options)]
        else:
            raise ValueError(f"unknown mock strategy {self.strategy}")

        return self._answer(
            task,
            answer,
            json.dumps({"answer": answer, "confidence": 0.5}),
            5.0,
            confidence=0.5,
            metadata={"strategy": self.strategy},
        )
