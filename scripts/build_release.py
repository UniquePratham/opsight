"""Rebuild the release from immutable raw predictions, never cached metric summaries."""

from __future__ import annotations

import argparse
import json
import csv
import html
from pathlib import Path

from opsight.benchmark import build_benchmark_manifest, write_benchmark_manifest
from opsight.dataset import load_dataset
from opsight.evaluation.metrics import compute_metrics
from opsight.evaluation.scorer import score_prediction
from opsight.reporting.research import build_research_bundle, compute_validations
from opsight.schemas import Prediction, PredictionStatus
from opsight.generator.quotas import assign_split
from opsight.dataset import load_scenarios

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
    validations = compute_validations(args.dataset, args.output)
    rejected = {v["task_id"] for v in validations if not v["valid"]}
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
                                  experiment_kind=capabilities.get("experiment_kind"),
                                  excluded=rejected)
        if metrics.recorded != len(packages):
            raise ValueError(f"active run {name} does not cover the whole benchmark")
        if metrics.total_tasks != len(packages) - len(rejected):
            raise ValueError(f"active run {name} scoring population is inconsistent")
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
    run["validation"] = {"validation": {key: bundle["validation"][key] for key in ("tasks", "valid", "invalid", "scoring_population")}}
    # The research bundle is the single source of truth for the accepted population. Copy
    # its metrics back onto the run so report.json and research.json cannot disagree; the
    # site build refuses to publish when they do.
    canonical = {entry["model"]: entry["metrics"] for entry in bundle["models"]}
    for model in run["models"]:
        name = model["metadata"]["name"]
        if name in canonical:
            model["metrics"] = canonical[name]
    mutation_path = args.output / "mutations.json"
    if mutation_path.exists():
        run["validation"]["mutations"] = json.loads(mutation_path.read_text(encoding="utf-8"))["legacy"]
    frontier_path = ROOT / "runs" / "frontier-heldout" / "run.json"
    frontier = json.loads(frontier_path.read_text(encoding="utf-8")) if frontier_path.exists() else None
    run["frontier"] = {"status": "not_run", "requested_tasks": frontier["task_count"], "raw_predictions": sum(len(m["predictions"]) for m in frontier["models"]),
                       "reason": "; ".join(m["skip_reason"] for m in frontier["models"])} if frontier else None

    # Real question-conditioned runs. The first is on the previously published test split and
    # is labelled as such; the second is on a freshly generated, never-published held-out set.
    run["frontier_runs"] = []
    for label, path, disclosure in (
        ("published-test-split", ROOT / "runs" / "frontier-qwen" / "run.json",
         "Previously published test split; references were public before this run."),
        ("fresh-heldout-002", ROOT / "runs" / "heldout-002-qwen" / "run.json",
         "Generated after the previous release; no scenario, image or question is reused."),
    ):
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        for model in payload["models"]:
            metrics = model["metrics"]
            run["frontier_runs"].append({
                "label": label,
                "run_id": payload["run_id"],
                "model": model["metadata"]["name"],
                "model_id": model["metadata"]["model_id"],
                "provider": model["metadata"]["provider"],
                "input_mode": metrics.get("input_mode"),
                "experiment_kind": metrics.get("experiment_kind"),
                "question_conditioned": model["metadata"].get("supports_question_conditioning"),
                "requested": metrics["total_tasks"],
                "attempted": metrics["attempted"],
                "scorable": metrics["scorable"],
                "correct": metrics["correct"],
                "accuracy": metrics["accuracy"],
                "coverage": metrics["coverage"],
                "status_counts": metrics["status_counts"],
                "latency": metrics["latency"],
                "by_family": metrics["by_family"],
                "disclosure": disclosure,
            })
    (args.output / "report.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    legacy_path = ROOT / "runs" / "legacy-120" / "run.json"
    if legacy_path.exists():
        legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
        history = {"label": "Legacy baseline - original 120-task evaluation",
                   "run_id": legacy["run_id"], "task_count": legacy["task_count"],
                   "models": [{"name": m["metadata"]["name"], "metrics": m["metrics"]} for m in legacy["models"]]}
        (args.output / "history.json").write_text(json.dumps([history], indent=2), encoding="utf-8")
    public = args.output / "public"
    public.mkdir(exist_ok=True)
    scenarios = load_scenarios(args.dataset / "scenarios")
    protected = {p.task.task_id for p in packages if assign_split(scenarios[p.task.scenario_id]).value == "test"}
    envelope = {"run_id": run["run_id"], "benchmark_version": manifest["benchmark_version"], "dataset_fingerprint": manifest["dataset_fingerprint"]}
    public_metrics = [{"name": m["metadata"]["name"], "metrics": {k: v for k, v in m["metrics"].items() if k != "confusion"}} for m in models]
    (public / "metrics.json").write_text(json.dumps({**envelope, "models": public_metrics, "frontier": run["frontier"],
                                                     "frontier_runs": run["frontier_runs"]}, indent=2), encoding="utf-8")
    predictions = []
    failures = []
    for model in models:
        for prediction in model["predictions"]:
            private = prediction["task_id"] in protected
            record = {**envelope, "model": model["metadata"]["name"], "task_id": prediction["task_id"],
                      "input_mode": prediction["input_mode"], "latency_ms": prediction["latency_ms"],
                      "status": "scored_private" if private and prediction["status"] in ("correct", "incorrect") else prediction["status"],
                      "predicted_answer": None if private else prediction["predicted_answer"],
                      "reference_answer": None if private else by_id[prediction["task_id"]].ground_truth.correct_answer,
                      "reference_withheld": private}
            predictions.append(record)
            if not private and prediction["status"] == "incorrect" and len(failures) < 6:
                package = by_id[prediction["task_id"]]
                failures.append({**record, "question": package.task.question, "family": package.task.family.value,
                                 "evidence": [r.model_dump(mode="json") for r in package.evidence.evidence_regions],
                                 "image": f"/tasks/{package.task.task_id}.png", "classification": "heuristic family-based " + package.task.family.value})
    (public / "predictions.jsonl").write_text("\n".join(json.dumps(p) for p in predictions) + "\n", encoding="utf-8")
    with (public / "predictions.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(predictions[0]))
        writer.writeheader()
        writer.writerows(predictions)
    (public / "validation.json").write_text(json.dumps({**envelope, **{k: v for k, v in bundle["validation"].items() if k != "results"},
        "results": [{k: v for k, v in item.items() if k != "raster"} for item in bundle["validation"]["results"]]}, indent=2), encoding="utf-8")
    cf = bundle["counterfactuals"]
    (public / "counterfactuals.json").write_text(json.dumps({**envelope, "statistics": cf.get("statistics"),
        "cases": [{k: v for k, v in case.items() if k not in ("mutated_scenario",)} for case in cf.get("cases", []) if case["task_id"] not in protected]}, indent=2), encoding="utf-8")
    (public / "failures.json").write_text(json.dumps({**envelope, "examples": failures}, indent=2), encoding="utf-8")
    (public / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    rows = "".join(f"<tr><td>{html.escape(m['name'])}</td><td>{m['metrics']['correct']}/{m['metrics']['scorable']}</td><td>{m['metrics']['scorable']}/{m['metrics']['total_tasks']}</td><td>{m['metrics']['correct']}/{m['metrics']['total_tasks']}</td><td>{html.escape(m['metrics']['input_mode'])}</td></tr>" for m in public_metrics)
    examples = "".join(f"<article><h3>{html.escape(f['task_id'])}</h3><img width='800' src='{f['image']}' alt='Actual task dashboard'/><p>{html.escape(f['question'])}</p><p>Expected: {html.escape(f['reference_answer'])}; predicted: {html.escape(f['predicted_answer'])}.</p><p>{html.escape(f['classification'])}</p></article>" for f in failures)
    (public / "research.html").write_text(f"<!doctype html><html lang='en'><meta charset='utf-8'><title>OpsSight research report</title><style>body{{font:16px Arial;max-width:1100px;margin:40px auto;padding:20px;line-height:1.6}}td,th{{padding:8px;text-align:left;border-bottom:1px solid #ddd}}img{{max-width:100%;height:auto}}code{{overflow-wrap:anywhere}}</style><h1>OpsSight research report</h1><p>Run <code>{run['run_id']}</code>; version {manifest['benchmark_version']}; fingerprint <code>{manifest['dataset_fingerprint']}</code>.</p><p>{len(packages)} tasks, {manifest['scenario_count']} scenarios. {bundle['validation']['valid']} valid, {bundle['validation']['invalid']} rejected by current audit; {bundle['validation']['review_required']} require review.</p><table><tr><th>Mode</th><th>Correct/scorable</th><th>Coverage</th><th>Exact match</th><th>Input</th></tr>{rows}</table><p>Incompatible input modes are separate experiments, not a ranking. Wilson intervals and all denominators are in metrics.json. Frontier: not run (credentials absent). Human approvals: {bundle['review']['approved']}.</p><p>Test references were previously disclosed. Current public downloads withhold answer-dependent test records; existing results are historical baselines, not an unseen-test claim.</p><h2>Public failure examples</h2>{examples}</html>", encoding="utf-8")
    print(f"{manifest['benchmark_version']}: {len(packages)} tasks, {manifest['scenario_count']} scenarios")
    print(f"run: {run['run_id']}; explicit abstention corrections: {len(run['classification_corrections'])}")


if __name__ == "__main__":
    main()
