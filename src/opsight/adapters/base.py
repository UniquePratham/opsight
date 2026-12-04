"""Provider-independent vision model adapter interface.

Every adapter returns a ``Prediction`` with an explicit status.  The status taxonomy is the
point: an API failure, a timeout and an unparseable response are *not* wrong answers, and
the scorer must never count them as such.
"""

from __future__ import annotations

import abc
import time
from dataclasses import dataclass
from pathlib import Path

from ..schemas import ModelMetadata, Prediction, PredictionStatus, Task
from .capabilities import ModelCapabilities


@dataclass(frozen=True)
class AdapterConfig:
    name: str
    model_id: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    timeout: float = 60.0
    max_retries: int = 2
    requests_per_minute: int = 60
    extra: dict | None = None


class VisionModelAdapter(abc.ABC):
    """The contract every evaluated model implements."""

    def __init__(self, config: AdapterConfig) -> None:
        self.config = config
        self._initialized = False

    # -- lifecycle ----------------------------------------------------------------
    def initialize(self) -> None:
        """Load weights, open a client, or validate credentials."""
        self._initialized = True

    def close(self) -> None:
        self._initialized = False

    @property
    def available(self) -> bool:
        """Whether this adapter can actually run (credentials present, runtime importable)."""
        return True

    @abc.abstractmethod
    def get_metadata(self) -> ModelMetadata:
        ...

    @abc.abstractmethod
    def get_capabilities(self) -> ModelCapabilities:
        """What this adapter can actually do, verified against its SDK or API.

        Declared rather than inferred: a report must be able to state what the model
        received without reading the adapter source.
        """

    @abc.abstractmethod
    def predict(self, image_path: Path, task: Task) -> Prediction:
        ...

    # -- helpers ------------------------------------------------------------------
    def _unsupported(self, task: Task, reason: str) -> Prediction:
        return Prediction(
            task_id=task.task_id,
            model=self.config.name,
            status=PredictionStatus.UNSUPPORTED,
            error=reason,
            input_mode=self.get_capabilities().input_mode,
        )

    def _provider_error(self, task: Task, reason: str, latency_ms: float | None = None) -> Prediction:
        return Prediction(
            task_id=task.task_id,
            model=self.config.name,
            status=PredictionStatus.PROVIDER_ERROR,
            error=reason,
            latency_ms=latency_ms,
            input_mode=self.get_capabilities().input_mode,
        )

    def _timeout(self, task: Task, reason: str, latency_ms: float | None = None) -> Prediction:
        return Prediction(
            task_id=task.task_id,
            model=self.config.name,
            status=PredictionStatus.TIMEOUT,
            error=reason,
            latency_ms=latency_ms,
            input_mode=self.get_capabilities().input_mode,
        )

    def _abstained(self, task: Task, raw: str, reason: str, latency_ms: float | None = None) -> Prediction:
        """The model deliberately declined to answer.

        Distinct from ``unparseable``: a refusal is a decision, a parse failure is not. The
        two are reported separately because they mean different things about the model.
        """
        capabilities = self.get_capabilities()
        return Prediction(
            task_id=task.task_id,
            model=self.config.name,
            status=PredictionStatus.ABSTAINED,
            raw_response=raw,
            error=reason,
            latency_ms=latency_ms,
            input_mode=capabilities.input_mode,
            metadata={
                "input_mode": capabilities.input_mode.value,
                "experiment_kind": capabilities.experiment_kind.value,
            },
        )

    def _unparseable(self, task: Task, raw: str, reason: str, latency_ms: float | None = None) -> Prediction:
        capabilities = self.get_capabilities()
        return Prediction(
            task_id=task.task_id,
            model=self.config.name,
            status=PredictionStatus.UNPARSEABLE,
            raw_response=raw,
            error=reason,
            latency_ms=latency_ms,
            input_mode=capabilities.input_mode,
            metadata={
                "input_mode": capabilities.input_mode.value,
                "experiment_kind": capabilities.experiment_kind.value,
            },
        )

    def _answer(
        self,
        task: Task,
        answer: str,
        raw: str,
        latency_ms: float,
        confidence: float | None = None,
        cost_usd: float | None = None,
        metadata: dict | None = None,
    ) -> Prediction:
        """Record a parsed answer.

        The status is provisional: the scorer decides correct versus incorrect by comparing
        against the reference answer. ``input_mode`` is stamped from the adapter's own
        capability declaration, so every prediction carries what the model actually received.
        """
        capabilities = self.get_capabilities()
        merged = dict(metadata or {})
        merged.setdefault("input_mode", capabilities.input_mode.value)
        merged.setdefault("experiment_kind", capabilities.experiment_kind.value)
        return Prediction(
            task_id=task.task_id,
            model=self.config.name,
            status=PredictionStatus.CORRECT,  # provisional; the scorer decides
            predicted_answer=answer,
            raw_response=raw,
            latency_ms=latency_ms,
            confidence=confidence,
            cost_usd=cost_usd,
            input_mode=capabilities.input_mode,
            metadata=merged,
        )


def normalize_answer(raw: str, options: list[str]) -> str | None:
    """Map a free-text model answer onto one of the offered options.

    Returns ``None`` when the answer cannot be mapped, which the caller records as
    unparseable rather than as an incorrect answer.
    """
    if not raw:
        return None
    text = raw.strip().strip("\"'`").strip()
    if text in options:
        return text

    lowered = text.lower()
    for option in options:
        if option.lower() == lowered:
            return option

    # Accept an answer wrapped in prose, e.g. "The answer is P-204."
    matches = [option for option in options if option.lower() in lowered]
    if len(matches) == 1:
        return matches[0]

    # Accept a bare letter choice (A/B/C/D) mapped by position.
    if len(text) == 1 and text.upper() in "ABCD":
        index = "ABCD".index(text.upper())
        if index < len(options):
            return options[index]

    return None


class Timer:
    """Wall-clock timer for inference latency."""

    def __enter__(self) -> "Timer":
        self._start = time.perf_counter()
        self.elapsed_ms = 0.0
        return self

    def __exit__(self, *exc) -> None:
        self.elapsed_ms = (time.perf_counter() - self._start) * 1000.0
