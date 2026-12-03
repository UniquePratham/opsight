"""Quota-driven dataset generation.

The original pipeline generated a fixed number of scenarios and accepted whatever family
mix fell out. That produced a benchmark where one family had 32 tasks and another had 7,
which cannot support a per-capability comparison.

This module keeps generating scenarios until every family reaches its quota, or until a
documented attempt limit is reached. It reports the acceptance rate and the shortfall, so a
family that is hard to satisfy is visible rather than silently under-represented.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..config import get_logger
from ..dataset import write_package, write_scenario
from ..generator.scenarios import GenerationRequest, generate_scenario, plan_requests
from ..questions import build_tasks
from ..renderer import render_scenario
from ..schemas import Family, Scenario, TaskPackage
from .quotas import (
    DifficultyScore,
    QuotaPlan,
    QuotaProgress,
    Split,
    assign_split,
    calibrate_difficulty,
    scenario_fingerprint,
)

logger = get_logger("generator.quota_pipeline")


@dataclass
class GeneratedTask:
    """A task plus the metadata the quota loop attaches to it."""

    package: TaskPackage
    scenario: Scenario
    split: Split
    difficulty: DifficultyScore
    fingerprint: str


@dataclass
class QuotaRun:
    tasks: list[GeneratedTask] = field(default_factory=list)
    progress: QuotaProgress = field(default_factory=QuotaProgress)
    plan: QuotaPlan = field(default_factory=QuotaPlan)

    def as_dict(self) -> dict:
        return {
            "quota": self.progress.as_dict(self.plan),
            "tasks": len(self.tasks),
            "by_split": {
                split.value: sum(1 for t in self.tasks if t.split is split) for split in Split
            },
            "by_family": {
                family.value: sum(1 for t in self.tasks if t.package.task.family is family)
                for family in Family
            },
            "by_difficulty": {
                level.value: sum(1 for t in self.tasks if t.difficulty.label is level)
                for level in ("easy", "medium", "dense")
                if level in {"easy", "medium", "hard"}
            },
        }


def generate_to_quota(
    plan: QuotaPlan,
    *,
    seed: int,
    output: Path,
    anomaly_rate: float = 0.35,
    history_points: int = 12,
    start_index: int = 1,
    progress_callback=None,
) -> QuotaRun:
    """Generate scenarios until every family quota is met or the attempt limit is hit.

    ``anomaly_rate`` is raised above the original 0.25 because anomaly tasks are the
    scarcest family: a scenario without an injected anomaly can never produce one, so the
    quota is unreachable at a low rate.
    """
    run = QuotaRun(plan=plan)
    counts: dict[Family, int] = {family: 0 for family in Family}
    run.progress.counts = counts

    # Plan more scenarios than the quota needs, because not every scenario yields a task in
    # every family. The attempt limit is what bounds the work.
    batch = max(plan.max_scenarios, 1)
    requests = plan_requests(
        batch,
        seed,
        layouts=("grid", "sidebar", "multi_column", "equipment_centric", "alarm_focused", "chart_heavy"),
        themes=("dark", "light", "high_contrast", "compact"),
        complexities=("simple", "moderate", "dense"),
        resolutions=((1600, 900), (1440, 900), (1280, 720)),
        anomaly_rate=anomaly_rate,
        history_points=history_points,
        start_index=start_index,
    )

    for request in requests:
        if run.progress.satisfied(plan):
            break
        if run.progress.scenarios_attempted >= plan.max_scenarios:
            logger.warning("attempt limit %d reached before quotas were met", plan.max_scenarios)
            break

        run.progress.scenarios_attempted += 1
        scenario = generate_scenario(request)

        # A scenario whose families are all already satisfied is skipped before rendering,
        # which is the expensive step.
        needed = [family for family, target in plan.per_family.items() if counts[family] < target]
        if not needed:
            break

        scenario_dir = output / "scenarios" / scenario.scenario_id
        try:
            manifest = render_scenario(scenario, scenario_dir)
        except Exception as exc:  # pragma: no cover - renderer failure
            logger.error("render failed for %s: %s", scenario.scenario_id, exc)
            continue

        result = build_tasks(
            scenario,
            manifest,
            tasks_per_scenario=plan.tasks_per_scenario,
            families=tuple(needed),
            split=assign_split(scenario).value,
        )
        for template, reason in result.rejected:
            run.progress.rejected_templates[template] = (
                run.progress.rejected_templates.get(template, 0) + 1
            )

        if not result.packages:
            continue

        run.progress.scenarios_generated += 1
        write_scenario(scenario, output / "scenarios")

        for package in result.packages:
            family = package.task.family
            if counts[family] >= plan.per_family[family]:
                continue
            counts[family] += 1
            write_package(package, output / "tasks")
            run.tasks.append(
                GeneratedTask(
                    package=package,
                    scenario=scenario,
                    split=assign_split(scenario),
                    difficulty=calibrate_difficulty(package, scenario),
                    fingerprint=scenario_fingerprint(scenario),
                )
            )

        if progress_callback is not None:
            progress_callback(run.progress, plan)

    return run
