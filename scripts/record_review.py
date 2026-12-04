"""Append a human decision tied to a task in the evaluator-only review pack."""

import argparse
import json
from pathlib import Path

from opsight.validation.review import ReviewDecision, ReviewRecord, read_reviews, write_reviews

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, default=ROOT / "reports" / "review-pack")
    parser.add_argument("--task", required=True)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--decision", choices=[d.value for d in ReviewDecision], required=True)
    parser.add_argument("--reason", default="")
    args = parser.parse_args()
    manifest = json.loads((args.pack / "review-pack.json").read_text(encoding="utf-8"))
    if args.task not in {t["task_id"] for t in manifest["tasks"]}:
        parser.error("task is not in this review pack")
    if not args.reviewer.strip():
        parser.error("reviewer must be identified")
    queue = read_reviews(args.pack / "reviews.json")
    queue.add(ReviewRecord(task_id=args.task, reviewer=args.reviewer, decision=ReviewDecision(args.decision),
                           reason=args.reason, dataset_fingerprint=manifest["dataset_fingerprint"]))
    write_reviews(queue, args.pack / "reviews.json")
    print(queue.statistics(manifest["total"]))


if __name__ == "__main__":
    main()
