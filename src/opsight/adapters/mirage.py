"""Mirage adapter (Cactus Compute).

Mirage is a compact local vision model with two documented entry points:

``describe(image, sections=..., fields=...)``
    Returns a structured record: scene, objects with boxes, OCR text with boxes, relations,
    and a short reasoning trace.  It is **not** a chat interface and takes no question.

``extract(image, form)``
    Fills a constrained form.  A field with an ``enum`` returns the selected value plus a
    probability for every candidate.

That shapes the adapter honestly:

* ``extract`` is used for multiple-choice tasks, because an ``enum`` field is exactly a
  four-option decision.  The question text cannot be passed to Mirage, so the adapter
  records that limitation in the prediction metadata rather than pretending otherwise.
* ``describe`` is used for a separate, clearly labelled perception-only experiment: OCR
  text is read from the image and matched against the options.  This is reported as a
  distinct mode, never mixed into the decision-form score.

No other model interprets Mirage's output.  The answer is either Mirage's own enum
selection or a literal string match against Mirage's own OCR output.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..schemas import ModelMetadata, Prediction, PredictionStatus, Task
from .base import AdapterConfig, Timer, VisionModelAdapter, normalize_answer
from .capabilities import MIRAGE_DECISION, MIRAGE_OCR, MIRAGE_PERCEPTION, ModelCapabilities

# Mirage's decision form returns this sentinel when it declines to choose.
_ABSTAIN = "-"


class MirageAdapter(VisionModelAdapter):
    """Local Mirage baseline.

    ``mode`` selects the experiment:

    ``decision``
        ``extract`` with an enum of the four options.  This is the primary baseline.
    ``ocr``
        ``describe(sections=["text"])`` and a literal match of the OCR strings against the
        options.  A perception-only experiment, reported separately.
    """

    def __init__(self, config: AdapterConfig, mode: str = "decision") -> None:
        super().__init__(config)
        self.mode = mode
        self._model = None
        self._import_error: str | None = None

    @property
    def available(self) -> bool:
        if self._import_error is not None:
            return False
        try:
            import cactus  # noqa: F401
        except Exception as exc:  # pragma: no cover - depends on the host
            self._import_error = str(exc)
            return False
        return True

    def initialize(self) -> None:
        if self._model is not None:
            return
        os.environ.setdefault("CACTUS_TELEMETRY", "0")
        try:
            import cactus
        except Exception as exc:
            self._import_error = str(exc)
            raise RuntimeError(f"cactus-compute is not importable: {exc}") from exc
        weights = os.environ.get("CACTUS_MIRAGE_WEIGHTS") or None
        self._model = cactus.Mirage(weights=weights) if weights else cactus.Mirage()
        self._initialized = True

    def close(self) -> None:
        self._model = None
        self._initialized = False

    def get_metadata(self) -> ModelMetadata:
        capabilities = self.get_capabilities()
        return ModelMetadata(
            name=self.config.name,
            provider="mirage",
            model_id=self.config.model_id or "Cactus-Compute/mirage",
            supports_question_conditioning=False,
            notes=capabilities.notes,
            capabilities=capabilities.as_dict(),
        )

    def get_capabilities(self) -> ModelCapabilities:
        if self.mode == "ocr":
            return MIRAGE_OCR
        if self.mode == "perception":
            return MIRAGE_PERCEPTION
        return MIRAGE_DECISION

    def predict(self, image_path: Path, task: Task) -> Prediction:
        if not self.available:
            return self._unsupported(task, f"cactus-compute unavailable: {self._import_error}")
        try:
            self.initialize()
        except Exception as exc:
            return self._provider_error(task, f"model initialisation failed: {exc}")

        if self.mode == "ocr":
            return self._predict_ocr(image_path, task)
        return self._predict_decision(image_path, task)

    # -- decision form ------------------------------------------------------------
    def _predict_decision(self, image_path: Path, task: Task) -> Prediction:
        form = {"answer": {"enum": list(task.options)}}
        with Timer() as timer:
            try:
                result = self._model.extract(str(image_path), form)
            except Exception as exc:
                return self._provider_error(task, f"extract failed: {exc}", timer.elapsed_ms)

        raw = json.dumps(result, ensure_ascii=False)
        field = (result or {}).get("form", {}).get("answer")
        if not isinstance(field, dict):
            return self._unparseable(task, raw, "extract returned no answer field", timer.elapsed_ms)

        value = field.get("value")
        probabilities = field.get("probabilities") or {}
        if value in (None, _ABSTAIN):
            # The decision form returned the abstain sentinel. That is a deliberate refusal,
            # not a parse failure, so it is recorded as abstained.
            return self._abstained(
                task,
                raw,
                "model abstained from the decision form",
                timer.elapsed_ms,
            )

        answer = normalize_answer(str(value), task.options)
        if answer is None:
            return self._unparseable(task, raw, f"value {value!r} is not one of the options", timer.elapsed_ms)

        confidence = probabilities.get(answer)
        return self._answer(
            task,
            answer,
            raw,
            timer.elapsed_ms,
            confidence=float(confidence) if isinstance(confidence, (int, float)) else None,
            metadata={
                "mode": "decision",
                "probabilities": probabilities,
                "question_conditioned": False,
                "note": "Mirage's decision form scores the options against the image; the question text is not an input.",
            },
        )

    # -- OCR perception experiment ------------------------------------------------
    def _predict_ocr(self, image_path: Path, task: Task) -> Prediction:
        """Answer by locating the option text in Mirage's OCR output.

        This is a *perception* experiment, not question answering: it can only succeed when
        exactly one option appears in the image.  On a dashboard that shows every machine
        identifier, several options are always present, so the honest outcome is an
        abstention.  That is recorded as unparseable rather than guessed.
        """
        with Timer() as timer:
            try:
                result = self._model.describe(str(image_path), sections=["text"])
            except Exception as exc:
                return self._provider_error(task, f"describe failed: {exc}", timer.elapsed_ms)

        raw = json.dumps(result, ensure_ascii=False)
        lines = [item.get("string", "") for item in (result or {}).get("text", [])]
        joined = " ".join(lines)

        matches = [option for option in task.options if option.lower() in joined.lower()]
        if len(matches) == 1:
            return self._answer(
                task,
                matches[0],
                raw,
                timer.elapsed_ms,
                metadata={
                    "mode": "ocr",
                    "ocr_lines": lines,
                    "question_conditioned": False,
                    "note": "Perception-only experiment: exactly one option was found in Mirage's OCR output.",
                },
            )
        if len(matches) > 1:
            # Several options are visible, so the option cannot be selected without the
            # question. That is an abstention, not a parse failure.
            return self._abstained(
                task,
                raw,
                f"OCR text contains {len(matches)} of the options ({', '.join(matches)}), "
                "so the option cannot be selected without the question",
                timer.elapsed_ms,
            )
        return self._abstained(
            task, raw, "no option appears in the OCR output", timer.elapsed_ms
        )
