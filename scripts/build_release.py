"""Rebuild the release from immutable raw predictions, never cached metric summaries."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from opsight.benchmark import build_benchmark_manifest, write_benchmark_manifest
from opsight.dataset import load_dataset
from opsight.evaluation.metrics import compute_metrics
from opsight.evaluation.scorer import score_prediction
from opsight.reporting.research import build_research_bundle
from opsight.schemas import Prediction, PredictionStatus

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "datasets" / "full")
    parser.add_argument("--run", type=Path, default=ROOT / "runs" / "final-submission" / "run.json")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "release")
    parser.add_argument("--version", default="opsight-final-001")
    args = parser.parse_args()
    manifest = build_benchmark_manifest(args.dataset, args.version)
    packages = load_dataset(args.dataset / "tasks")
    by_id = {p.task.task_id: p for p in packages}
    raw = json.loads(args.run.read_text(encoding="utf-8"))
    run = {**raw, "run_id": raw["run_id"] + "-rescored-v2", "benchmark": manifest,
           "source_run_id": raw["run_id"], "source_run": str(args.run),
           "classification_corrections": []}
    models = []
    for original in raw["models"]:
        model = dict(original)
        name = model["metadata"]["name"]
        capabilities = model["metadata"].get("capabilities") or {}
        predictions = []
        for record in original["predictions"]:
            prediction = Prediction.model_validate(record)
            error = prediction.error or ""
            # The old scorer changed ABSTAINED to UNPARSEABLE. Recover only the
            # three explicit abstention paths whose provenance is present in the log.
            if prediction.status is PredictionStatus.UNPARSEABLE and (
                error == "model abstained from the decision form"
                or error == "no option appears in the OCR output"
                or (error.startswith("OCR text contains ") and error.endswith("so the option cannot be selected without the question"))
            ):
                run["classification_corrections"].append({"model": name, "task_id": prediction.task_id,
                                                        "from": "unparseable", "to": "abstained", "reason": error})
                prediction = prediction.model_copy(update={"status": PredictionStatus.ABSTAINED})
            prediction = prediction.model_copy(update={
                "run_id": run["run_id"], "dataset_version": manifest["benchmark_version"],
                "dataset_fingerprint": manifest["dataset_fingerprint"],
                "reference_answer": by_id[prediction.task_id].ground_truth.correct_answer,
            })
            predictions.append(score_prediction(by_id[prediction.task_id], prediction))
        metrics = compute_metrics(name, packages, predictions,
                                  input_mode=capabilities.get("input_mode"),
                                  experiment_kind=capabilities.get("experiment_kind"))
        if metrics.recorded != len(packages):
            raise ValueError(f"active run {name} does not cover the whole benchmark")
        model["metrics"] = metrics.as_dict()
        model["predictions"] = [p.model_dump(mode="json") for p in predictions]
        models.append(model)
    run["models"] = models
    args.output.mkdir(parents=True, exist_ok=True)
    write_benchmark_manifest(manifest, args.output / "benchmark_manifest.json")
    (args.output / "run.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    bundle = build_research_bundle(args.dataset, run_path=args.output / "run.json",
                                  counterfactual_path=ROOT / "reports" / "counterfactual" / "counterfactual.json",
                                  review_path=ROOT / "reports" / "review-pack" / "reviews.json",
                                  output=args.output / "research", seed=42)
    run["validation"] = {"validation": {key: bundle["validation"][key] for key in ("tasks", "valid", "invalid")}}
    (args.output / "report.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    legacy_path = ROOT / "runs" / "legacy-120" / "run.json"
    if legacy_path.exists():
        legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
        history = {"label": "Legacy baseline - original 120-task evaluation",
                   "run_id": legacy["run_id"], "task_count": legacy["task_count"],
                   "models": [{"name": m["metadata"]["name"], "metrics": m["metrics"]} for m in legacy["models"]]}
        (args.output / "history.json").write_text(json.dumps([history], indent=2), encoding="utf-8")
    print(f"{manifest['benchmark_version']}: {len(packages)} tasks, {manifest['scenario_count']} scenarios")
    print(f"run: {run['run_id']}; explicit abstention corrections: {len(run['classification_corrections'])}")


if __name__ == "__main__":
    main()
