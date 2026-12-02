"""Run the full benchmark: generate, validate, evaluate, report.

Usage:
    python scripts/run_benchmark.py --count 40 --seed 42 --models mirage,mirage-ocr
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from opsight.adapters import build_adapters
from opsight.config import configure_logging, load_config
from opsight.dataset import load_dataset, load_scenarios
from opsight.evaluation.analysis import collect_failures
from opsight.evaluation.runner import run_evaluation, write_run
from opsight.pipeline import generate_dataset, validate_dataset
from opsight.reporting import (
    accuracy_by_group,
    build_report,
    failure_categories,
    latency_chart,
    model_comparison,
    status_breakdown,
    write_json_report,
)
from opsight.schemas import Prediction
from opsight.validation.counterfactual import build_counterfactual
from opsight.validation.mutation import mutation_summary, run_mutations


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the OpsSight benchmark end to end.")
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dataset", type=Path, default=Path("datasets/demo"))
    parser.add_argument("--run", type=Path, default=Path("runs/latest"))
    parser.add_argument("--report", type=Path, default=Path("reports/latest"))
    parser.add_argument("--models", default="mirage,mirage-ocr")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--counterfactuals", type=int, default=3)
    args = parser.parse_args()

    configure_logging("INFO")
    config = load_config()

    print("=== generate ===")
    generation = generate_dataset(
        args.dataset, count=args.count, seed=args.seed, config=config.generation
    )
    print(json.dumps(generation.as_dict(), indent=2))

    print("=== validate ===")
    validation = validate_dataset(args.dataset)
    print(json.dumps({k: v for k, v in validation.items() if k != "failures"}, indent=2))

    print("=== evaluate ===")
    packages = load_dataset(args.dataset / "tasks")
    if args.limit:
        packages = packages[: args.limit]
    names = [name.strip() for name in args.models.split(",") if name.strip()]
    adapters = build_adapters(config.models, names)
    run = run_evaluation(packages, adapters, dataset=str(args.dataset))
    write_run(run, args.run)
    for model in run.models:
        if model.skipped:
            print(f"{model.metadata.name}: SKIPPED - {model.skip_reason}")
        else:
            print(
                f"{model.metadata.name}: {model.metrics.correct}/{model.metrics.scorable} correct "
                f"({(model.metrics.accuracy.value or 0) * 100:.1f}%)"
            )

    print("=== report ===")
    run_data = json.loads((args.run / "run.json").read_text(encoding="utf-8"))
    scenarios = load_scenarios(args.dataset / "scenarios")
    charts_dir = args.report / "charts"

    failures = {}
    for model in run_data["models"]:
        if model.get("skipped"):
            continue
        predictions = [Prediction.model_validate(p) for p in model.get("predictions", [])]
        failures[model["metadata"]["name"]] = collect_failures(
            packages, predictions, model["metadata"]["name"]
        )

    charts = {
        "comparison": model_comparison(run_data["models"], charts_dir / "comparison.png"),
        "status": status_breakdown(run_data["models"], charts_dir / "status.png"),
        "latency": latency_chart(run_data["models"], charts_dir / "latency.png"),
    }
    for model in run_data["models"]:
        if model.get("skipped"):
            continue
        name = model["metadata"]["name"]
        metrics = model["metrics"]
        charts[f"{name}-family"] = accuracy_by_group(
            metrics["by_family"], f"{name}: accuracy by capability", charts_dir / f"{name}-family.png"
        )
        counts: dict[str, int] = {}
        for case in failures.get(name, []):
            counts[case.category] = counts.get(case.category, 0) + 1
        charts[f"{name}-failures"] = failure_categories(counts, charts_dir / f"{name}-failures.png")

    mutation_result = None
    counterfactual_results = []
    if packages:
        sample = packages[0]
        scenario = scenarios.get(sample.task.scenario_id)
        if scenario is not None:
            mutation_result = mutation_summary(run_mutations(sample, scenario))
        for package in packages[: args.counterfactuals]:
            scenario = scenarios.get(package.task.scenario_id)
            if scenario is None:
                continue
            try:
                counterfactual_results.append(
                    build_counterfactual(scenario, package, args.report / "counterfactuals").as_dict()
                )
            except Exception as exc:
                counterfactual_results.append(
                    {
                        "task_id": package.task.task_id,
                        "template": package.ground_truth.template,
                        "original_answer": package.ground_truth.correct_answer,
                        "counterfactual_answer": "",
                        "changed": False,
                        "mutation": f"failed: {exc}",
                    }
                )

    html_path = build_report(
        run_data,
        packages,
        failures,
        charts,
        args.report,
        generation_report=generation.as_dict(),
        validation_summary=validation,
        mutation_summary=mutation_result,
        counterfactuals=counterfactual_results,
    )
    json_path = write_json_report(
        run_data,
        args.report,
        extra={
            "validation": validation,
            "mutations": mutation_result,
            "counterfactuals": counterfactual_results,
        },
    )
    print(f"HTML report: {html_path}")
    print(f"JSON report: {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
