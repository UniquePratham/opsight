"""Scoring.

The scorer is the only place that decides whether a prediction is correct.  It never
converts an infrastructure failure into an incorrect answer: only a prediction that
actually produced an answer is scored, and everything else is reported in its own bucket.
"""

from __future__ import annotations

import re

from ..schemas import Prediction, PredictionStatus, TaskPackage


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9.]", "", text.strip().lower())


def score_prediction(package: TaskPackage, prediction: Prediction) -> Prediction:
    """Return a copy of the prediction with its final status resolved."""
    if prediction.status in (
        PredictionStatus.ABSTAINED,
        PredictionStatus.TIMEOUT,
        PredictionStatus.UNSUPPORTED,
        PredictionStatus.PROVIDER_ERROR,
        PredictionStatus.UNPARSEABLE,
        PredictionStatus.SKIPPED,
    ):
        return prediction

    if prediction.predicted_answer is None:
        return prediction.model_copy(update={"status": PredictionStatus.UNPARSEABLE})

    expected = _normalize(package.ground_truth.correct_answer)
    actual = _normalize(prediction.predicted_answer)
    status = PredictionStatus.CORRECT if expected == actual else PredictionStatus.INCORRECT
    return prediction.model_copy(update={"status": status})


def is_scorable(prediction: Prediction) -> bool:
    return prediction.status in (PredictionStatus.CORRECT, PredictionStatus.INCORRECT)
