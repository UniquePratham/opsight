"""Evaluate only the tasks a run has not yet covered, and merge the results.

Re-running a 300-task Mirage evaluation takes over an hour. When a handful of tasks are
added to a dataset, evaluating only the new ones and merging is both faster and more honest
than re-running everything: the existing predictions are unchanged, and the merged run
records that it was assembled from two passes.

The merge refuses to proceed if a task would be evaluated twice, so a stale prediction can
never silently shadow a fresh one.
"""

from __future__ import annotations

import json
from pathlib import Path

from opsight.adapters import build_adapters
from opsight.config import load_config
from opsight.dataset import load_dataset
from opsight.evaluation.metrics import compute_metrics
from opsight.evaluation.runner import run_evaluation
from opsight.schemas import Prediction

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "full"
RUN = ROOT / "runs" / "final-submission" / "run.json"


def main() -> int:
    packages = load_dataset(DATASET / "tasks")
    by_id = {p.task.task_id: p for p in packages}
    existing = json.loads(RUN.read_text(encoding="utf-8"))

    covered: dict[str, set[str]] = {}
    for model in existing["models"]:
        name = model["metadata"]["name"]
        covered[name] = {p["task_id"] for p in model["predictions"]}

    missing = {
        name: [by_id[t] for t in sorted(set(by_id) - ids) if t in by_id]
        for name, ids in covered.items()
    }
    for name, tasks in missing.items():
        print(f"{name}: {len(tasks)} tasks not yet evaluated")

    if not any(missing.values()):
        print("every task is already covered")
        return 0

    models = load_config().models
    names = list(missing)
    adapters = build_adapters(models, names)

    # Evaluate only the uncovered tasks, one model at a time.
    fresh: dict[str, list[Prediction]] = {}
    for adapter in adapters:
        name = adapter.get_metadata().name
        tasks = missing.get(name, [])
        if not tasks:
            continue
        print(f"evaluating {len(tasks)} tasks for {name} ...")
        run = run_evaluation(tasks, [adapter], dataset=str(DATASET))
        fresh[name] = run.models[0].predictions
        print(f"  {name}: {len(fresh[name])} new predictions")

    # Merge, refusing to double-count.
    for model in existing["models"]:
        name = model["metadata"]["name"]
        new_predictions = fresh.get(name, [])
        if not new_predictions:
            continue
        seen = {p["task_id"] for p in model["predictions"]}
        overlap = seen & {p.task_id for p in new_predictions}
        if overlap:
            raise SystemExit(f"{name}: {len(overlap)} tasks would be evaluated twice")
        model["predictions"].extend(p.model_dump(mode="json") for p in new_predictions)

        # Recompute the metrics over the merged set.
        all_predictions = [Prediction.model_validate(p) for p in model["predictions"]]
        metrics = compute_metrics(
            name,
            packages,
            all_predictions,
            input_mode=(model["metadata"].get("capabilities") or {}).get("input_mode"),
            experiment_kind=(model["metadata"].get("capabilities") or {}).get("experiment_kind"),
        )
        model["metrics"] = metrics.as_dict()
        print(f"  {name}: {metrics.correct}/{metrics.scorable} correct of {metrics.total_tasks}")

    existing["task_count"] = len(packages)
    existing["merged_passes"] = existing.get("merged_passes", 1) + 1
    RUN.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    print(f"merged run written to {RUN}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
