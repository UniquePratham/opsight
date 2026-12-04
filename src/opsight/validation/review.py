"""Human review workflow.

A benchmark that only machines have checked is a benchmark with one kind of evidence. This
module adds an auditable human layer: a reviewer inspects a task's screenshot, question,
options, reference answer and evidence crops, then records a decision.

Two rules make the layer trustworthy:

1. **A reviewer cannot change a reference answer.** The only decisions are approve, flag and
   reject. A wrong answer is fixed by correcting the scenario or the oracle, never by editing
   the task, so the task stays reproducible from its seed.
2. **Every decision is recorded with its reason and the reviewer's identity**, so an audit
   can reconstruct who decided what and why.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReviewDecision(str, Enum):
    APPROVE = "approve"
    FLAG_AMBIGUITY = "flag_ambiguity"
    FLAG_LEGIBILITY = "flag_legibility"
    FLAG_EVIDENCE = "flag_evidence"
    REJECT = "reject"


class ReviewRecord(BaseModel):
    """One reviewer's decision on one task.

    Immutable once written: a later decision is a new record, so the history is auditable
    rather than overwritten.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str
    reviewer: str
    decision: ReviewDecision
    reason: str = ""
    reviewed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    dataset_fingerprint: str = ""
    """Ties the decision to the exact dataset it was made against."""

    @model_validator(mode="after")
    def _reason_required_for_non_approval(self) -> "ReviewRecord":
        """A flag or rejection without a reason is not actionable."""
        if self.decision is not ReviewDecision.APPROVE and not self.reason.strip():
            raise ValueError(f"a {self.decision.value} decision requires a reason")
        return self

    def as_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "reviewer": self.reviewer,
            "decision": self.decision.value,
            "reason": self.reason,
            "reviewed_at": self.reviewed_at,
            "dataset_fingerprint": self.dataset_fingerprint,
        }


@dataclass
class ReviewQueue:
    """The tasks awaiting review, and the decisions recorded so far."""

    records: list[ReviewRecord] = field(default_factory=list)

    def add(self, record: ReviewRecord) -> None:
        self.records.append(record)

    def latest_for(self, task_id: str) -> ReviewRecord | None:
        """The most recent decision for a task, since a task can be reviewed twice."""
        for record in reversed(self.records):
            if record.task_id == task_id:
                return record
        return None

    @property
    def approved(self) -> list[str]:
        return [r.task_id for r in self.records if r.decision is ReviewDecision.APPROVE]

    @property
    def rejected(self) -> list[str]:
        return [r.task_id for r in self.records if r.decision is ReviewDecision.REJECT]

    @property
    def flagged(self) -> list[str]:
        return [
            r.task_id
            for r in self.records
            if r.decision
            in (
                ReviewDecision.FLAG_AMBIGUITY,
                ReviewDecision.FLAG_LEGIBILITY,
                ReviewDecision.FLAG_EVIDENCE,
            )
        ]

    def statistics(self, total_tasks: int) -> dict:
        """Review coverage and outcome, with the denominator stated."""
        reviewed = {r.task_id for r in self.records}
        latest = [self.latest_for(task_id) for task_id in reviewed]
        approved = sum(r.decision is ReviewDecision.APPROVE for r in latest)
        rejected = sum(r.decision is ReviewDecision.REJECT for r in latest)
        flagged = len(latest) - approved - rejected
        return {
            "total_tasks": total_tasks,
            "reviewed": len(reviewed),
            "coverage": len(reviewed) / total_tasks if total_tasks else None,
            "approved": approved,
            "rejected": rejected,
            "flagged": flagged,
            "acceptance_rate": (
                approved / len(reviewed) if reviewed else None
            ),
            "decisions": len(self.records),
        }

    def as_dict(self) -> dict:
        return {"records": [r.as_dict() for r in self.records]}

    @classmethod
    def from_dict(cls, payload: dict) -> "ReviewQueue":
        return cls(records=[ReviewRecord(**item) for item in payload.get("records", [])])


def sample_for_review(
    task_ids: list[str],
    *,
    fraction: float = 0.10,
    seed: int = 42,
) -> list[str]:
    """Choose an auditable random sample of tasks to review.

    The sample is seeded, so the same dataset always yields the same review set. That makes
    the audit reproducible rather than a different subset each time.
    """
    if not task_ids:
        return []
    count = max(1, int(round(len(task_ids) * fraction)))
    count = min(count, len(task_ids))
    rng = random.Random(seed)
    return sorted(rng.sample(sorted(task_ids), count))


def write_reviews(queue: ReviewQueue, path: Path) -> Path:
    if path.exists():
        existing = read_reviews(path)
        if queue.records[:len(existing.records)] != existing.records:
            raise ValueError("review history is append-only; refusing to remove or alter decisions")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(queue.as_dict(), indent=2), encoding="utf-8")
    return path


def read_reviews(path: Path) -> ReviewQueue:
    if not path.exists():
        return ReviewQueue()
    return ReviewQueue.from_dict(json.loads(path.read_text(encoding="utf-8")))
