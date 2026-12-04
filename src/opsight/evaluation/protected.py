"""Evaluator-only scoring. Reference files are never part of the static website."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from ..dataset import read_package
from ..schemas import Prediction
from .metrics import compute_metrics
from .scorer import score_prediction


def score_submission(dataset: Path, submission: Path, output: Path) -> dict:
    records = [Prediction.model_validate_json(line) for line in submission.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not records:
        raise ValueError("submission contains no predictions")
    models = {p.model for p in records}
    if len(models) != 1:
        raise ValueError("one model is required per submission")
    ids = [p.task_id for p in records]
    if len(ids) != len(set(ids)) or any(not re.fullmatch(r"[A-Za-z0-9_-]+", task_id) for task_id in ids):
        raise ValueError("duplicate or invalid task identifier")
    output.mkdir(parents=True, exist_ok=True)
    received = output / "received.jsonl"
    # Exclusive creation is the submission commit: no reference has been read yet.
    with received.open("x", encoding="utf-8") as handle:
        for record in records:
            handle.write(record.model_dump_json() + "\n")
    packages = [read_package(dataset / "tasks" / task_id) for task_id in ids]
    scored = [score_prediction(package, record) for package, record in zip(packages, records)]
    result = {"received_at": datetime.now(timezone.utc).isoformat(), "scope": "submitted task subset",
              "metrics": compute_metrics(records[0].model, packages, scored).as_dict(),
              "predictions": [p.model_dump(mode="json") for p in scored]}
    (output / "scored.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
