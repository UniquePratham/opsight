"""Publish the review queue as a public, answer-free artifact.

The review interface needs task identity, the flag, the decision, the reviewer and the
timestamp. It must not publish the reference answer or the oracle trace for a task whose
reference is withheld, so this export carries only what a reviewer recorded.
"""

from __future__ import annotations

import json
from pathlib import Path

from opsight.dataset import load_dataset, load_scenarios
from opsight.generator.quotas import assign_split
from opsight.validation.review import read_reviews

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "reports" / "release"
OUTPUT = RELEASE / "public" / "review-queue.json"

STATUS = {
    "approve": "approved",
    "reject": "rejected",
    "flag_ambiguity": "needs_adjudication",
    "flag_legibility": "needs_adjudication",
    "flag_evidence": "needs_adjudication",
}


def main() -> int:
    research = json.loads((RELEASE / "research" / "research.json").read_text(encoding="utf-8"))
    flagged = {r["task_id"]: r for r in research["validation"]["results"] if r["review_required"]}
    packages = {p.task.task_id: p for p in load_dataset(ROOT / "datasets" / "full" / "tasks")}
    scenarios = load_scenarios(ROOT / "datasets" / "full" / "scenarios")
    decisions = {r.task_id: r for r in read_reviews(ROOT / "reports" / "review-flagged" / "reviews.json").records}

    rows = []
    for task_id, result in sorted(flagged.items()):
        package = packages[task_id]
        record = decisions.get(task_id)
        rows.append({
            "task_id": task_id,
            "scenario_id": package.task.scenario_id,
            "family": package.task.family.value,
            "split": assign_split(scenarios[package.task.scenario_id]).value,
            "question": package.task.question,
            "flags": result["warnings"],
            "validation_errors": result["errors"],
            "status": STATUS.get(record.decision.value, "pending") if record else "pending",
            "decision": record.decision.value if record else None,
            "reviewer": record.reviewer if record else None,
            "reviewer_kind": "model" if record and "model" in record.reviewer else ("human" if record else None),
            "reason": record.reason if record else None,
            "reviewed_at": record.reviewed_at if record else None,
        })

    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    payload = {
        "schema": "opsight-review-queue-v1",
        "dataset_fingerprint": research["manifest"]["dataset_fingerprint"],
        "total": len(rows),
        "counts": counts,
        "human_reviewed": sum(1 for row in rows if row["reviewer_kind"] == "human"),
        "model_reviewed": sum(1 for row in rows if row["reviewer_kind"] == "model"),
        "disclosure": (
            "Decisions recorded by model inspection are not human review. A task marked "
            "needs_adjudication requires a human to confirm the covered evidence before reuse."
        ),
        "tasks": rows,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in payload.items() if k != "tasks"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
