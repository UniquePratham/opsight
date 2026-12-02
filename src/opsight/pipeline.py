"""End-to-end pipeline: generate, render, ask, validate, persist.

This module is the only place that knows the order of the stages.  Each stage is a pure
function of the previous stage's output, which is what keeps the separation between
scenario generation, rendering, question generation, reference calculation and validation
explicit rather than implied.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import GenerationConfig, get_logger
from .dataset import write_package, write_scenario
from .generator import generate_scenario, plan_requests
from .questions import build_tasks
from .renderer import render_scenario
from .renderer.screenshot import RenderOverflowError
from .schemas import Family, Scenario, TaskPackage
from .validation.task_quality import ValidationResult, validate_package

logger = get_logger("pipeline")


@dataclass
class GenerationReport:
    requested: int = 0
    scenarios: int = 0
    tasks: int = 0
    valid_tasks: int = 0
    invalid_tasks: int = 0
    render_failures: int = 0
    rejected_templates: dict[str, int] = field(default_factory=dict)
    family_counts: dict[str, int] = field(default_factory=dict)
    layout_counts: dict[str, int] = field(default_factory=dict)
    theme_counts: dict[str, int] = field(default_factory=dict)
    resolution_counts: dict[str, int] = field(default_factory=dict)
    difficulty_counts: dict[str, int] = field(default_factory=dict)
    validation_issues: dict[str, int] = field(default_factory=dict)
    duration_s: float = 0.0

    def as_dict(self) -> dict:
        return {
            "requested": self.requested,
            "scenarios": self.scenarios,
            "tasks": self.tasks,
            "valid_tasks": self.valid_tasks,
            "invalid_tasks": self.invalid_tasks,
            "render_failures": self.render_failures,
            "rejected_templates": dict(sorted(self.rejected_templates.items(), key=lambda kv: -kv[1])),
            "family_counts": dict(sorted(self.family_counts.items())),
            "layout_counts": dict(sorted(self.layout_counts.items())),
            "theme_counts": dict(sorted(self.theme_counts.items())),
            "resolution_counts": dict(sorted(self.resolution_counts.items())),
            "difficulty_counts": dict(sorted(self.difficulty_counts.items())),
            "validation_issues": dict(sorted(self.validation_issues.items(), key=lambda kv: -kv[1])),
            "duration_s": self.duration_s,
        }


def generate_dataset(
    output_dir: Path,
    *,
    count: int,
    seed: int,
    config: GenerationConfig,
    tasks_per_scenario: int | None = None,
    families: tuple[Family, ...] | None = None,
    split: str = "test",
    keep_invalid: bool = False,
    progress: callable | None = None,
) -> GenerationReport:
    """Generate ``count`` scenarios and their tasks into ``output_dir``."""
    started = time.perf_counter()
    report = GenerationReport(requested=count)
    tasks_per_scenario = tasks_per_scenario or config.tasks_per_scenario

    requests = plan_requests(
        count=count,
        seed=seed,
        layouts=config.layouts,
        themes=config.themes,
        complexities=config.complexities,
        resolutions=config.resolutions,
        anomaly_rate=config.anomaly_rate,
        history_points=config.history_points,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    scenarios_dir = output_dir / "scenarios"
    tasks_dir = output_dir / "tasks"

    for index, request in enumerate(requests):
        scenario = generate_scenario(request)
        write_scenario(scenario, scenarios_dir)
        report.scenarios += 1

        try:
            manifest = render_scenario(scenario, scenarios_dir / scenario.scenario_id)
        except RenderOverflowError as exc:
            report.render_failures += 1
            logger.warning("render failed: %s", exc)
            continue

        result = build_tasks(
            scenario,
            manifest,
            tasks_per_scenario=tasks_per_scenario,
            families=families,
            split=split,
        )
        for template_name, reason in result.rejected:
            report.rejected_templates[template_name] = report.rejected_templates.get(template_name, 0) + 1

        for package in result.packages:
            validation = validate_package(package, scenario)
            report.tasks += 1
            if validation.valid:
                report.valid_tasks += 1
                write_package(package, tasks_dir)
            else:
                report.invalid_tasks += 1
                for issue in validation.errors:
                    report.validation_issues[issue.code] = report.validation_issues.get(issue.code, 0) + 1
                if keep_invalid:
                    write_package(package, tasks_dir / "_invalid")

            report.family_counts[package.task.family.value] = (
                report.family_counts.get(package.task.family.value, 0) + 1
            )
            report.layout_counts[package.task.layout.value] = (
                report.layout_counts.get(package.task.layout.value, 0) + 1
            )
            report.theme_counts[package.task.theme.value] = report.theme_counts.get(package.task.theme.value, 0) + 1
            report.resolution_counts[package.task.resolution.label] = (
                report.resolution_counts.get(package.task.resolution.label, 0) + 1
            )
            report.difficulty_counts[package.task.difficulty.value] = (
                report.difficulty_counts.get(package.task.difficulty.value, 0) + 1
            )

        if progress is not None:
            progress(index + 1, len(requests), scenario.scenario_id)

    report.duration_s = time.perf_counter() - started
    (output_dir / "generation_report.json").write_text(
        json.dumps(report.as_dict(), indent=2), encoding="utf-8"
    )
    return report


def validate_dataset(dataset_dir: Path) -> dict:
    """Re-validate every persisted task against its scenario."""
    from .dataset import load_dataset, load_scenarios

    packages = load_dataset(dataset_dir / "tasks")
    scenarios = load_scenarios(dataset_dir / "scenarios")

    results: list[ValidationResult] = []
    for package in packages:
        scenario = scenarios.get(package.task.scenario_id)
        if scenario is None:
            results.append(
                ValidationResult(
                    task_id=package.task.task_id,
                    valid=False,
                    issues=[],
                )
            )
            continue
        results.append(validate_package(package, scenario))

    summary = {
        "tasks": len(results),
        "valid": sum(1 for r in results if r.valid),
        "invalid": sum(1 for r in results if not r.valid),
        "issues": {},
        "failures": [
            {"task_id": r.task_id, "issues": [i.model_dump() for i in r.errors]}
            for r in results
            if not r.valid
        ],
    }
    for result in results:
        for issue in result.issues:
            summary["issues"][issue.code] = summary["issues"].get(issue.code, 0) + 1
    return summary
