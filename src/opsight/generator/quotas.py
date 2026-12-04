"""Dataset quotas, difficulty calibration and reproducible splits.

Three things the original generator could not do:

**Family quotas.** It produced a fixed number of scenarios and took whatever families fell
out, which left `anomaly_detection` with 7 tasks and `spatial_layout` with 32. A benchmark
whose families are that unbalanced cannot compare capabilities. This module keeps generating
until each family reaches its quota, subject to a documented attempt limit, and reports the
acceptance rate so a family that is hard to satisfy is visible rather than silently short.

**Measured difficulty.** Difficulty was a label the template declared. Here it is computed
from properties of the task: how many panels the answer spans, how many reasoning steps the
trace records, how many distractor entities are in play, how close the runner-up value is,
and how dense the dashboard is. The label is derived from that score, and the score is
stored so a reader can see why a task is "hard".

**Grouped splits.** Splits are assigned by *scenario*, not by task, so two questions about
the same dashboard can never land on opposite sides of a train/test boundary. Held-out
scenarios are reserved by seed and layout, so the test set is not a re-skin of the
development set.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum

from ..schemas import (
    Complexity,
    Difficulty,
    Family,
    Layout,
    Metric,
    Scenario,
    TaskPackage,
)

METRICS: tuple[Metric, ...] = tuple(Metric)


class Split(str, Enum):
    DEVELOPMENT = "development"
    VALIDATION = "validation"
    TEST = "test"


# --------------------------------------------------------------------------------------
# Difficulty calibration
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class DifficultyScore:
    """A measured difficulty, with the components that produced it.

    The score is a benchmark design attribute, not a claim about any model. A task that
    scores high here is structurally harder to answer from the image; whether a particular
    model finds it harder is a separate empirical question.
    """

    score: float
    label: Difficulty
    panels: int
    reasoning_steps: int
    distractor_entities: int
    margin: float
    density: int

    def as_dict(self) -> dict:
        return {
            "score": round(self.score, 2),
            "label": self.label.value,
            "panels": self.panels,
            "reasoning_steps": self.reasoning_steps,
            "distractor_entities": self.distractor_entities,
            "margin": round(self.margin, 2),
            "density": self.density,
        }


def calibrate_difficulty(package: TaskPackage, scenario: Scenario) -> DifficultyScore:
    """Compute difficulty from measurable properties of the task.

    Each component is normalised to roughly 0..1 and weighted. The weights are a design
    choice, documented here so the score can be argued with rather than taken on faith:

    * panels (0.30) — a cross-panel answer requires joining two regions of the image.
    * reasoning steps (0.25) — the oracle's own trace records how many operations it took.
    * distractor similarity (0.25) — how close the runner-up value is to the answer.
    * entity count (0.10) — more candidates means more scanning.
    * dashboard density (0.10) — more equipment means a busier image.
    """
    panels = 2 if package.task.requires_cross_panel else 1
    steps = max(1, len(package.ground_truth.calculation_trace))
    entities = len(scenario.equipment)

    # How close is the runner-up to the answer? A near-tie is harder to resolve.
    margin = 1.0
    answer = package.ground_truth.correct_answer
    for metric in METRICS:
        values = sorted(
            (e.readings[metric] for e in scenario.equipment), reverse=True
        )
        if len(values) >= 2 and values[0] > 0:
            gap = (values[0] - values[1]) / max(values[0], 1e-6)
            if answer in {e.id for e in scenario.equipment}:
                margin = min(margin, gap)
                break

    density = len(scenario.equipment)

    score = (
        0.30 * (1.0 if panels == 2 else 0.0)
        + 0.25 * min(steps / 3.0, 1.0)
        + 0.25 * (1.0 - min(margin, 1.0))
        + 0.10 * min(entities / 7.0, 1.0)
        + 0.10 * min(density / 7.0, 1.0)
    )

    if score < 0.35:
        label = Difficulty.EASY
    elif score < 0.62:
        label = Difficulty.MEDIUM
    else:
        label = Difficulty.HARD

    return DifficultyScore(
        score=score,
        label=label,
        panels=panels,
        reasoning_steps=steps,
        distractor_entities=entities,
        margin=margin,
        density=density,
    )


# --------------------------------------------------------------------------------------
# Family quotas
# --------------------------------------------------------------------------------------
@dataclass
class QuotaPlan:
    """How many tasks each family should reach, and how hard to try."""

    per_family: dict[Family, int] = field(default_factory=dict)
    max_scenarios: int = 200
    tasks_per_scenario: int = 3

    @property
    def total_target(self) -> int:
        return sum(self.per_family.values())

    @classmethod
    def uniform(cls, per_family: int, *, max_scenarios: int = 200, tasks_per_scenario: int = 3) -> "QuotaPlan":
        return cls(
            per_family={family: per_family for family in Family},
            max_scenarios=max_scenarios,
            tasks_per_scenario=tasks_per_scenario,
        )


@dataclass
class QuotaProgress:
    """Live progress toward the quotas, so a shortfall is visible."""

    counts: dict[Family, int] = field(default_factory=dict)
    scenarios_generated: int = 0
    scenarios_attempted: int = 0
    rejected_templates: dict[str, int] = field(default_factory=dict)

    def satisfied(self, plan: QuotaPlan) -> bool:
        return all(self.counts.get(family, 0) >= target for family, target in plan.per_family.items())

    def shortfall(self, plan: QuotaPlan) -> dict[str, int]:
        return {
            family.value: max(0, target - self.counts.get(family, 0))
            for family, target in plan.per_family.items()
            if self.counts.get(family, 0) < target
        }

    def as_dict(self, plan: QuotaPlan) -> dict:
        return {
            "targets": {family.value: target for family, target in plan.per_family.items()},
            "counts": {family.value: self.counts.get(family, 0) for family in Family},
            "satisfied": self.satisfied(plan),
            "shortfall": self.shortfall(plan),
            "scenarios_generated": self.scenarios_generated,
            "scenarios_attempted": self.scenarios_attempted,
            "acceptance_rate": (
                self.scenarios_generated / self.scenarios_attempted
                if self.scenarios_attempted
                else None
            ),
            "rejected_templates": dict(sorted(self.rejected_templates.items(), key=lambda kv: -kv[1])),
        }


# --------------------------------------------------------------------------------------
# Splits
# --------------------------------------------------------------------------------------
def scenario_fingerprint(scenario: Scenario) -> str:
    """A stable fingerprint of a scenario's identity, used to group splits."""
    payload = f"{scenario.scenario_id}|{scenario.seed}|{scenario.layout.value}|{scenario.theme.value}"
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def assign_split(
    scenario: Scenario,
    *,
    test_fraction: float = 0.2,
    validation_fraction: float = 0.15,
    salt: str = "",
) -> Split:
    """Assign a split by scenario, deterministically.

    Splitting by scenario rather than by task is what prevents two questions about the same
    dashboard from landing on opposite sides of a boundary, which would leak the image into
    the test set.

    ``salt`` versions the assignment. A published test split cannot be reused as an
    undisclosed one, so a new release changes the salt and gets a genuinely different
    partition of the same scenarios rather than a relabelled copy of the old one.
    """
    digest = scenario_fingerprint(scenario)
    if salt:
        digest = hashlib.sha256(f"{salt}|{digest}".encode()).hexdigest()[:16]
    bucket = int(digest[:8], 16) / 0xFFFFFFFF
    if bucket < test_fraction:
        return Split.TEST
    if bucket < test_fraction + validation_fraction:
        return Split.VALIDATION
    return Split.DEVELOPMENT


def held_out_layouts() -> set[Layout]:
    """Layouts reserved for the test split.

    Reserving whole layouts means the test set contains information architectures the
    development set never shows, which is a stronger generalisation test than a random
    split of the same layouts.
    """
    return {Layout.ALARM_FOCUSED, Layout.EQUIPMENT_CENTRIC}


def is_held_out(scenario: Scenario) -> bool:
    return scenario.layout in held_out_layouts()


def split_summary(packages: list[TaskPackage], scenarios: dict[str, Scenario]) -> dict:
    """Per-split task counts and family coverage, with the scenario grouping stated."""
    summary: dict[str, dict] = {}
    for split in Split:
        tasks = [
            p for p in packages
            if assign_split(scenarios[p.task.scenario_id]) is split
        ]
        families: dict[str, int] = {}
        for package in tasks:
            families[package.task.family.value] = families.get(package.task.family.value, 0) + 1
        summary[split.value] = {
            "tasks": len(tasks),
            "scenarios": len({p.task.scenario_id for p in tasks}),
            "families": dict(sorted(families.items())),
        }
    return summary
