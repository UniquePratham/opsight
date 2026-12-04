"""OpsSight command line interface."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import typer

from .adapters import build_adapters
from .config import configure_logging, load_config
from .dataset import load_dataset, load_scenarios
from .evaluation.analysis import collect_failures
from .evaluation.runner import run_evaluation, write_run
from .pipeline import generate_dataset, validate_dataset
from .reporting import (
    accuracy_by_group,
    build_report,
    failure_categories,
    latency_chart,
    model_comparison,
    status_breakdown,
    write_json_report,
)
from .schemas import Family
from .validation.counterfactual import build_counterfactual
from .validation.mutation import mutation_summary, run_mutations

app = typer.Typer(
    add_completion=False,
    help="OpsSight - a reproducible Visual Task Factory for industrial operational dashboards.",
    no_args_is_help=True,
)


def _echo(message: str) -> None:
    typer.echo(message)


@app.command()
def generate(
    count: int = typer.Option(20, help="Number of scenarios to generate."),
    seed: int = typer.Option(42, help="Master random seed."),
    output: Path = typer.Option(Path("datasets/demo"), help="Output dataset directory."),
    tasks_per_scenario: int = typer.Option(3, help="Tasks to build per scenario."),
    split: str = typer.Option("test", help="Dataset split label."),
    families: str = typer.Option("", help="Comma-separated family filter, e.g. chart_trend,cross_panel."),
    keep_invalid: bool = typer.Option(False, help="Persist tasks that fail validation under _invalid/."),
    log_level: str = typer.Option("INFO", help="Log level."),
) -> None:
    """Generate scenarios, render dashboards, build tasks and validate them."""
    configure_logging(log_level)
    config = load_config()

    family_filter: tuple[Family, ...] | None = None
    if families.strip():
        try:
            family_filter = tuple(Family(name.strip()) for name in families.split(",") if name.strip())
        except ValueError as exc:
            raise typer.BadParameter(f"unknown family: {exc}") from exc

    if output.exists():
        shutil.rmtree(output)

    def progress(index: int, total: int, scenario_id: str) -> None:
        _echo(f"  [{index}/{total}] {scenario_id}")

    _echo(f"Generating {count} scenarios into {output} ...")
    report = generate_dataset(
        output,
        count=count,
        seed=seed,
        config=config.generation,
        tasks_per_scenario=tasks_per_scenario,
        families=family_filter,
        split=split,
        keep_invalid=keep_invalid,
        progress=progress,
    )

    _echo("")
    _echo(f"Scenarios:        {report.scenarios}")
    _echo(f"Tasks generated:  {report.tasks}")
    _echo(f"Tasks valid:      {report.valid_tasks}")
    _echo(f"Tasks invalid:    {report.invalid_tasks}")
    _echo(f"Render failures:  {report.render_failures}")
    _echo(f"Duration:         {report.duration_s:.1f}s")
    if report.family_counts:
        _echo("Families:         " + ", ".join(f"{k}={v}" for k, v in sorted(report.family_counts.items())))
    if report.invalid_tasks:
        _echo("Validation issues: " + json.dumps(report.validation_issues))
        raise typer.Exit(code=1)


@app.command()
def validate(
    dataset: Path = typer.Option(Path("datasets/demo"), help="Dataset directory."),
    log_level: str = typer.Option("INFO", help="Log level."),
) -> None:
    """Re-validate every persisted task in a dataset."""
    configure_logging(log_level)
    summary = validate_dataset(dataset)
    _echo(json.dumps(summary, indent=2))
    if summary["invalid"]:
        raise typer.Exit(code=1)


@app.command()
def preview(
    task: str = typer.Option(..., help="Task ID, e.g. OPS-0001-T01."),
    dataset: Path = typer.Option(Path("datasets/demo"), help="Dataset directory."),
) -> None:
    """Show one task with its reference answer and evidence."""
    directory = dataset / "tasks" / task
    if not directory.exists():
        raise typer.BadParameter(f"task {task} not found under {dataset / 'tasks'}")
    from .dataset import read_package

    package = read_package(directory)
    _echo(f"Task:       {package.task.task_id}")
    _echo(f"Scenario:   {package.task.scenario_id}")
    _echo(f"Family:     {package.task.family.value}")
    _echo(f"Template:   {package.task.template}")
    _echo(f"Difficulty: {package.task.difficulty.value}")
    _echo(f"Layout:     {package.task.layout.value} / {package.task.theme.value} / {package.task.resolution.label}")
    _echo(f"Image:      {package.task.image_path}")
    _echo("")
    _echo(f"Question:   {package.task.question}")
    for index, option in enumerate(package.task.options):
        marker = "*" if option == package.ground_truth.correct_answer else " "
        _echo(f"  {marker} {option}")
    _echo("")
    _echo(f"Answer:     {package.ground_truth.correct_answer}")
    _echo("Trace:")
    for line in package.ground_truth.calculation_trace:
        _echo(f"  - {line}")
    _echo("Evidence:")
    for region in package.evidence.evidence_regions:
        _echo(f"  - {region.element_id}: {region.description} {region.bbox_normalized}")


@app.command()
def evaluate(
    dataset: Path = typer.Option(Path("datasets/demo"), help="Dataset directory."),
    models: str = typer.Option("mirage", help="Comma-separated model names from configs/models.yaml."),
    output: Path = typer.Option(Path("runs/latest"), help="Run output directory."),
    limit: int = typer.Option(0, help="Evaluate at most N tasks (0 = all)."),
    split: str = typer.Option("", help="Scenario split: development, validation or test; blank means all."),
    log_level: str = typer.Option("INFO", help="Log level."),
) -> None:
    """Evaluate one or more models against a dataset."""
    configure_logging(log_level)
    config = load_config()

    packages = load_dataset(dataset / "tasks")
    if split:
        from .generator.quotas import Split, assign_split

        try:
            selected_split = Split(split)
        except ValueError as exc:
            raise typer.BadParameter("split must be development, validation or test") from exc
        scenarios = load_scenarios(dataset / "scenarios")
        packages = [p for p in packages if assign_split(scenarios[p.task.scenario_id]) is selected_split]
    if not packages:
        raise typer.BadParameter(f"no tasks found under {dataset / 'tasks'}")
    if limit:
        packages = packages[:limit]

    names = [name.strip() for name in models.split(",") if name.strip()]
    adapters = build_adapters(config.models, names)

    _echo(f"Evaluating {len(packages)} tasks with: {', '.join(names)}")

    def progress(model: str, index: int, total: int) -> None:
        if index == total or index % 10 == 0:
            _echo(f"  {model}: {index}/{total}")

    run = run_evaluation(packages, adapters, dataset=str(dataset), progress=progress)
    output.mkdir(parents=True, exist_ok=True)
    write_run(run, output)

    _echo("")
    for model in run.models:
        if model.skipped:
            _echo(f"{model.metadata.name}: SKIPPED - {model.skip_reason}")
            continue
        metrics = model.metrics
        _echo(
            f"{model.metadata.name}: {metrics.correct}/{metrics.scorable} correct "
            f"({(metrics.accuracy.value or 0) * 100:.1f}%), "
            f"{metrics.total_tasks} tasks, {model.duration_s:.1f}s"
        )
    _echo(f"Run written to {output / 'run.json'}")


@app.command()
def report(
    run: Path = typer.Option(Path("runs/latest"), help="Run directory containing run.json."),
    dataset: Path = typer.Option(Path("datasets/demo"), help="Dataset directory."),
    output: Path = typer.Option(Path("reports/latest"), help="Report output directory."),
    counterfactuals: int = typer.Option(3, help="Counterfactual pairs to build (0 to skip)."),
    mutations: bool = typer.Option(True, help="Run mutation testing."),
) -> None:
    """Build the HTML and JSON reports from a run."""
    from .evaluation.runner import read_run

    run_path = run / "run.json" if run.is_dir() else run
    if not run_path.exists():
        raise typer.BadParameter(f"run record not found at {run_path}")
    run_data = read_run(run_path)

    packages = load_dataset(dataset / "tasks")
    scenarios = load_scenarios(dataset / "scenarios")
    output.mkdir(parents=True, exist_ok=True)
    charts_dir = output / "charts"

    failures = {}
    for model in run_data.get("models", []):
        if model.get("skipped"):
            continue
        from .schemas import Prediction

        predictions = [Prediction.model_validate(p) for p in model.get("predictions", [])]
        failures[model["metadata"]["name"]] = collect_failures(packages, predictions, model["metadata"]["name"])

    charts = {
        "comparison": model_comparison(run_data.get("models", []), charts_dir / "comparison.png"),
        "status": status_breakdown(run_data.get("models", []), charts_dir / "status.png"),
        "latency": latency_chart(run_data.get("models", []), charts_dir / "latency.png"),
    }
    for model in run_data.get("models", []):
        if model.get("skipped"):
            continue
        name = model["metadata"]["name"]
        metrics = model["metrics"]
        charts[f"{name}-family"] = accuracy_by_group(
            metrics["by_family"], f"{name}: accuracy by capability", charts_dir / f"{name}-family.png"
        )
        charts[f"{name}-difficulty"] = accuracy_by_group(
            metrics["by_difficulty"], f"{name}: accuracy by difficulty", charts_dir / f"{name}-difficulty.png"
        )
        charts[f"{name}-failures"] = failure_categories(
            {k: v for k, v in _category_counts(failures.get(name, [])).items()},
            charts_dir / f"{name}-failures.png",
        )

    generation_report = None
    generation_path = dataset / "generation_report.json"
    if generation_path.exists():
        generation_report = json.loads(generation_path.read_text(encoding="utf-8"))

    validation_summary = validate_dataset(dataset) if packages else None

    mutation_result = None
    counterfactual_results: list[dict] = []
    if packages and scenarios:
        sample = packages[0]
        scenario = scenarios.get(sample.task.scenario_id)
        if scenario is not None and mutations:
            mutation_result = mutation_summary(run_mutations(sample, scenario))
        if scenario is not None and counterfactuals:
            for package in packages[:counterfactuals]:
                scenario = scenarios.get(package.task.scenario_id)
                if scenario is None:
                    continue
                try:
                    result = build_counterfactual(scenario, package, output / "counterfactuals")
                    counterfactual_results.append(result.as_dict())
                except Exception as exc:  # a counterfactual that cannot be built is reported, not hidden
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
        output,
        generation_report=generation_report,
        validation_summary=validation_summary,
        mutation_summary=mutation_result,
        counterfactuals=counterfactual_results,
    )
    json_path = write_json_report(
        run_data,
        output,
        extra={
            "validation": validation_summary,
            "mutations": mutation_result,
            "counterfactuals": counterfactual_results,
        },
    )
    _echo(f"HTML report: {html_path}")
    _echo(f"JSON report: {json_path}")


def _category_counts(cases) -> dict[str, int]:
    counts: dict[str, int] = {}
    for case in cases:
        counts[case.category] = counts.get(case.category, 0) + 1
    return counts


@app.command()
def demo(
    output: Path = typer.Option(Path("datasets/demo"), help="Dataset directory."),
    count: int = typer.Option(12, help="Scenarios to generate."),
    seed: int = typer.Option(42, help="Master seed."),
    models: str = typer.Option("mirage", help="Models to evaluate."),
    limit: int = typer.Option(12, help="Tasks to evaluate (0 = all)."),
) -> None:
    """Run the whole pipeline: generate, validate, evaluate, report."""
    _echo("=== 1/4 generate ===")
    generate(count=count, seed=seed, output=output, tasks_per_scenario=3, split="test", families="", keep_invalid=False, log_level="WARNING")
    _echo("")
    _echo("=== 2/4 validate ===")
    validate(dataset=output, log_level="WARNING")
    _echo("")
    _echo("=== 3/4 evaluate ===")
    evaluate(dataset=output, models=models, output=Path("runs/latest"), limit=limit, log_level="WARNING")
    _echo("")
    _echo("=== 4/4 report ===")
    report(run=Path("runs/latest"), dataset=output, output=Path("reports/latest"), counterfactuals=3, mutations=True)


if __name__ == "__main__":  # pragma: no cover
    app()
