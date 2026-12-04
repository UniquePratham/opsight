"""Build the research report bundle the website consumes.

One command produces every artefact the site needs, so the site never computes a statistic
itself and can never disagree with the pipeline:

    research.json   dataset composition, splits, difficulty, validation, counterfactuals,
                    model metrics with coverage, paired comparisons, error taxonomy,
                    run manifest
    tasks.json      the task list with validation status and difficulty score
    scenarios.json  the scenario list

Every figure in the bundle is read from the pipeline's own output. Nothing is typed by hand.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ..dataset import load_dataset, load_scenarios
from ..evaluation.baselines import all_baselines
from ..evaluation.comparison import (
    comparable_groups,
    compare_paired,
    error_distribution,
)
from ..evaluation.manifest import ModelSettings, build_manifest, write_manifest
from ..evaluation.metrics import compute_metrics
from ..generator.quotas import (
    Split,
    assign_split,
    calibrate_difficulty,
    split_summary,
)
from ..schemas import Prediction, PredictionStatus
from ..validation.review import ReviewQueue, read_reviews
from ..validation.task_quality import validate_package
from ..validation.registry import registry

def _load_predictions(run_path: Path) -> dict[str, list[Prediction]]:
    """Read per-model predictions from an evaluation run."""
    if not run_path.exists():
        return {}
    payload = json.loads(run_path.read_text(encoding="utf-8"))
    out: dict[str, list[Prediction]] = {}
    for model in payload.get("models", []):
        name = model.get("metadata", {}).get("name") or model.get("metrics", {}).get("model")
        if not name:
            continue
        out[name] = [Prediction.model_validate(p) for p in model.get("predictions", [])]
    return out


def compute_validations(dataset_root: Path, output: Path) -> list[dict]:
    """Run the registered checks over every task and return per-task verdicts.

    Shared by the research bundle and the release builder so the accepted population is
    computed once, from the same code, and cannot differ between the metrics and the site.
    """
    packages = load_dataset(dataset_root / "tasks")
    scenarios = load_scenarios(dataset_root / "scenarios")
    audit_path = output.parent.parent / "render-audit" / "render-audit.json"
    render_audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else None
    audited = {r["task_id"]: r for r in render_audit["results"]} if render_audit else {}
    validations = []
    for package in packages:
        verdict = validate_package(package, scenarios[package.task.scenario_id], crop_dir=output / "evidence-crops")
        audit = audited.get(package.task.task_id)
        if audit:
            for code in audit["issues"]:
                if code.startswith("evidence_"):
                    verdict.add(code, "Detected in independent render audit")
            if not audit["pixel_identical"]:
                verdict.add("raster_repaint_mismatch", "Current renderer does not reproduce archived pixels; old inference remains tied to the archived PNG.", severity="warning")
            verdict.finish()
        validations.append(
            {
                "task_id": package.task.task_id,
                "valid": verdict.valid,
                "checks": list(verdict.checks_run),
                "errors": [issue.code for issue in verdict.errors],
                "warnings": [issue.code for issue in verdict.warnings],
                "executions": verdict.executions,
                "review_required": bool(verdict.warnings),
                "raster": verdict.raster,
            }
        )
    return validations


def build_research_bundle(
    dataset_root: Path,
    *,
    run_path: Path | None = None,
    counterfactual_path: Path | None = None,
    review_path: Path | None = None,
    output: Path,
    seed: int | None = None,
) -> dict:
    packages = load_dataset(dataset_root / "tasks")
    scenarios = load_scenarios(dataset_root / "scenarios")
    audit_path = output.parent.parent / "render-audit" / "render-audit.json"
    render_audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else None

    # -- validation -----------------------------------------------------------
    validations = compute_validations(dataset_root, output)
    rejected = {v["task_id"] for v in validations if not v["valid"]}

    # -- difficulty -----------------------------------------------------------
    difficulties = {
        package.task.task_id: calibrate_difficulty(package, scenarios[package.task.scenario_id]).as_dict()
        for package in packages
    }

    # -- splits ---------------------------------------------------------------
    splits = split_summary(packages, scenarios)

    # -- models ---------------------------------------------------------------
    predictions_by_model = _load_predictions(run_path) if run_path else {}
    run_data = json.loads(run_path.read_text(encoding="utf-8")) if run_path else {}
    metadata_by_name = {m["metadata"]["name"]: m["metadata"] for m in run_data.get("models", [])}
    models: list[dict] = []
    for name, predictions in predictions_by_model.items():
        capabilities = metadata_by_name.get(name, {}).get("capabilities") or {}
        metrics = compute_metrics(name, packages, predictions,
                                  input_mode=capabilities.get("input_mode"),
                                  experiment_kind=capabilities.get("experiment_kind"),
                                  excluded=rejected)
        models.append(
            {
                "model": name,
                "metrics": metrics.as_dict(),
                "errors": error_distribution(packages, predictions),
            }
        )

    # -- paired comparisons ---------------------------------------------------
    comparisons = []
    names = list(predictions_by_model)
    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            kinds = {m["model"]: m["metrics"]["experiment_kind"] for m in models}
            if kinds[left] is None or kinds[left] != kinds[right]:
                continue
            comparison = compare_paired(
                left, right, packages, predictions_by_model[left], predictions_by_model[right]
            )
            comparisons.append(comparison.as_dict())

    # -- counterfactuals ------------------------------------------------------
    counterfactuals = {}
    if counterfactual_path and counterfactual_path.exists():
        counterfactuals = json.loads(counterfactual_path.read_text(encoding="utf-8"))

    # -- human review ---------------------------------------------------------
    reviews = read_reviews(review_path) if review_path else read_reviews(Path("/nonexistent"))
    review_stats = reviews.statistics(total_tasks=len(packages))
    # The flagged-task pack resolves the cases the audit could not settle. It is reported
    # separately so a 38-task targeted review is never presented as a review of all 309.
    flagged_path = Path(__file__).resolve().parents[3] / "reports" / "review-flagged" / "reviews.json"
    flagged_reviews = read_reviews(flagged_path) if flagged_path.exists() else ReviewQueue()
    flagged_stats = flagged_reviews.statistics(total_tasks=sum(1 for v in validations if v["review_required"]))

    # -- manifest -------------------------------------------------------------
    manifest = build_manifest(
        run_id=run_data.get("run_id", f"research-{dataset_root.name}"),
        dataset_root=dataset_root,
        task_count=len(packages),
        models=[
            ModelSettings(
                name=name,
                provider=metadata_by_name.get(name, {}).get("provider", "unknown"),
                model_id=metadata_by_name.get(name, {}).get("model_id"),
                input_mode=(next((m["metrics"].get("input_mode") for m in models if m["model"] == name), None)),
                experiment_kind=(
                    next((m["metrics"].get("experiment_kind") for m in models if m["model"] == name), None)
                ),
            )
            for name in names
        ],
        seed=seed,
        configuration={"dataset": str(dataset_root)},
    )

    bundle = {
        "dataset": {
            "path": str(dataset_root),
            "tasks": len(packages),
            "scenarios": len(scenarios),
            "families": dict(Counter(p.task.family.value for p in packages)),
            "difficulties": dict(Counter(p.task.difficulty.value for p in packages)),
            "layouts": dict(Counter(p.task.layout.value for p in packages)),
            "themes": dict(Counter(p.task.theme.value for p in packages)),
            "resolutions": dict(Counter(p.task.resolution.label for p in packages)),
            "splits": splits,
        },
        "validation": {
            "tasks": len(validations),
            "valid": sum(1 for v in validations if v["valid"]),
            "invalid": sum(1 for v in validations if not v["valid"]),
            "rejected_task_ids": sorted(rejected),
            "scoring_population": len(packages) - len(rejected),
            "checks": sorted({c for v in validations for c in v["checks"]}),
            "registry": registry(),
            "review_required": sum(v["review_required"] for v in validations),
            "check_summary": {check["id"]: dict(Counter(e["result"] for v in validations for e in v["executions"] if e["id"] == check["id"])) for check in registry()},
            "results": validations,
        },
        "difficulty": difficulties,
        "models": models,
        "comparisons": comparisons,
        "comparable_groups": comparable_groups(models),
        "baselines": all_baselines(packages),
        "counterfactuals": counterfactuals,
        "render_audit": {k: v for k, v in render_audit.items() if k != "results"} if render_audit else None,
        "review": review_stats,
        "flagged_review": flagged_stats,
        "manifest": manifest.as_dict(),
    }

    output.mkdir(parents=True, exist_ok=True)
    (output / "research.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    write_manifest(manifest, output)

    # A compact task list for the site's browser.
    (output / "tasks.json").write_text(
        json.dumps(
            [
                {
                    "task_id": p.task.task_id,
                    "scenario_id": p.task.scenario_id,
                    "family": p.task.family.value,
                    "template": p.task.template,
                    "question": p.task.question,
                    "options": list(p.task.options),
                    "answer": p.ground_truth.correct_answer,
                    "difficulty": p.task.difficulty.value,
                    "difficulty_score": difficulties[p.task.task_id]["score"],
                    "layout": p.task.layout.value,
                    "theme": p.task.theme.value,
                    "resolution": p.task.resolution.label,
                    "split": assign_split(scenarios[p.task.scenario_id]).value,
                    "valid": next(v["valid"] for v in validations if v["task_id"] == p.task.task_id),
                    "evidence": [r.element_id for r in p.evidence.evidence_regions],
                }
                for p in packages
            ],
            indent=2,
        ),
        encoding="utf-8",
    )

    return bundle
