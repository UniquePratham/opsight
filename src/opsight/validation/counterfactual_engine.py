"""Template-aware counterfactual engine.

A question is genuinely visual only if changing the visual evidence changes the answer, and
only if changing *irrelevant* evidence does not. The previous implementation tested only the
first half, on three sampled tasks, and counted a template that became invalid as a
non-result. That is not evidence of answer sensitivity.

This module tests both directions, per template, with preconditions preserved:

**Answer-changing** — mutate the evidence the answer depends on. The task must stay valid
and the answer must change.

**Answer-invariant** — mutate evidence the answer does not depend on. The task must stay
valid and the answer must stay the same.

A mutation that makes the template invalid is recorded as ``invalid``, never as a success.
The engine retries with a different mutation until it finds a valid one or exhausts a
documented attempt limit, and reports the attempt count so a low yield is visible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from ..schemas import (
    Equipment,
    Metric,
    Scenario,
    ScenarioView,
    TaskPackage,
)

METRICS: tuple[Metric, ...] = tuple(Metric)


class CounterfactualKind(str, Enum):
    ANSWER_CHANGING = "answer_changing"
    ANSWER_INVARIANT = "answer_invariant"


class CounterfactualOutcome(str, Enum):
    CHANGED = "changed"
    """Answer-changing test: the answer changed, as required."""
    UNCHANGED = "unchanged"
    """Answer-invariant test: the answer stayed the same, as required."""
    FAILED = "failed"
    """The mutation produced a valid task but the answer did not behave as required."""
    INVALID = "invalid"
    """The mutation made the template inapplicable. Never counted as a success."""
    EXHAUSTED = "exhausted"
    """No valid mutation was found within the attempt limit."""


@dataclass(frozen=True)
class CounterfactualCase:
    task_id: str
    template: str
    family: str
    kind: CounterfactualKind
    outcome: CounterfactualOutcome
    original_answer: str
    counterfactual_answer: str
    mutation: str
    attempts: int = 1
    question_unchanged: bool = False
    task_valid: bool = False
    evidence_verified: bool = False
    original_scenario: str = ""
    mutated_scenario: str = ""
    image_sha256: str = ""

    @property
    def succeeded(self) -> bool:
        """Whether this case demonstrates what it set out to demonstrate."""
        if self.kind is CounterfactualKind.ANSWER_CHANGING:
            return self.outcome is CounterfactualOutcome.CHANGED
        return self.outcome is CounterfactualOutcome.UNCHANGED

    def as_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "template": self.template,
            "family": self.family,
            "kind": self.kind.value,
            "outcome": self.outcome.value,
            "original_answer": self.original_answer,
            "counterfactual_answer": self.counterfactual_answer,
            "mutation": self.mutation,
            "attempts": self.attempts,
            "succeeded": self.succeeded,
            "question_unchanged": self.question_unchanged,
            "task_valid": self.task_valid,
            "evidence_verified": self.evidence_verified,
            "original_scenario": self.original_scenario,
            "mutated_scenario": self.mutated_scenario,
            "image_sha256": self.image_sha256,
        }


@dataclass
class CounterfactualReport:
    cases: list[CounterfactualCase] = field(default_factory=list)

    def add(self, case: CounterfactualCase) -> None:
        self.cases.append(case)

    def by_family(self) -> dict[str, dict[str, int]]:
        """Per-family counts, so a family with no coverage is visible rather than absent."""
        summary: dict[str, dict[str, int]] = {}
        for case in self.cases:
            entry = summary.setdefault(
                case.family,
                {
                    "answer_changing_requested": 0,
                    "answer_changing_succeeded": 0,
                    "answer_invariant_requested": 0,
                    "answer_invariant_succeeded": 0,
                    "invalid": 0,
                    "failed": 0,
                },
            )
            if case.kind is CounterfactualKind.ANSWER_CHANGING:
                entry["answer_changing_requested"] += 1
                if case.succeeded:
                    entry["answer_changing_succeeded"] += 1
            else:
                entry["answer_invariant_requested"] += 1
                if case.succeeded:
                    entry["answer_invariant_succeeded"] += 1
            if case.outcome is CounterfactualOutcome.INVALID:
                entry["invalid"] += 1
            if case.outcome is CounterfactualOutcome.FAILED:
                entry["failed"] += 1
        return summary

    def statistics(self) -> dict:
        changing = [c for c in self.cases if c.kind is CounterfactualKind.ANSWER_CHANGING]
        invariant = [c for c in self.cases if c.kind is CounterfactualKind.ANSWER_INVARIANT]
        return {
            "total": len(self.cases),
            "answer_changing_requested": len(changing),
            "answer_changing_succeeded": sum(1 for c in changing if c.succeeded),
            "answer_changing_rate": (
                sum(1 for c in changing if c.succeeded) / len(changing) if changing else None
            ),
            "answer_invariant_requested": len(invariant),
            "answer_invariant_succeeded": sum(1 for c in invariant if c.succeeded),
            "answer_invariant_rate": (
                sum(1 for c in invariant if c.succeeded) / len(invariant) if invariant else None
            ),
            "invalid": sum(1 for c in self.cases if c.outcome is CounterfactualOutcome.INVALID),
            "failed": sum(1 for c in self.cases if c.outcome is CounterfactualOutcome.FAILED),
            "exhausted": sum(1 for c in self.cases if c.outcome is CounterfactualOutcome.EXHAUSTED),
            "by_family": self.by_family(),
        }

    def as_dict(self) -> dict:
        return {
            "statistics": self.statistics(),
            "cases": [c.as_dict() for c in self.cases],
        }


# --------------------------------------------------------------------------------------
# Mutations
# --------------------------------------------------------------------------------------
def _replace_equipment(scenario: Scenario, updated: list[Equipment]) -> Scenario:
    return scenario.model_copy(update={"equipment": updated})


def _with_reading(scenario: Scenario, equipment_id: str, metric: Metric, value: float) -> Scenario:
    """Set one reading, and keep the charted history consistent with it."""
    updated = [
        item.model_copy(update={"readings": {**item.readings, metric: value}})
        if item.id == equipment_id
        else item
        for item in scenario.equipment
    ]
    history = {k: {m: list(v) for m, v in series.items()} for k, series in scenario.history.items()}
    if metric in history.get(equipment_id, {}):
        history[equipment_id][metric][-1] = value
    return scenario.model_copy(update={"equipment": updated, "history": history})


def _metric_of(package: TaskPackage) -> Metric | None:
    """The metric a task depends on, read from its own evidence element IDs."""
    for region in package.evidence.evidence_regions:
        for metric in METRICS:
            if region.element_id.endswith(f"-{metric.value}"):
                return metric
    return None


def _equipment_of(package: TaskPackage) -> str | None:
    for region in package.evidence.evidence_regions:
        if region.element_id.startswith("equip-"):
            parts = region.element_id.split("-")
            if len(parts) >= 3:
                return "-".join(parts[1:-1])
    return None


def answer_changing_mutations(
    scenario: Scenario, package: TaskPackage
) -> list[tuple[Scenario, str]]:
    """Mutations that should change this task's answer.

    Each mutation targets the evidence the question actually reads, and is large enough that
    the intended change is unambiguous rather than a rounding artefact.
    """
    template = package.ground_truth.template
    metric = _metric_of(package) or Metric.TEMPERATURE
    equipment_id = _equipment_of(package)
    mutations: list[tuple[Scenario, str]] = []

    if template in {"schematic_neighbour", "schematic_position", "between_equipment"}:
        order = sorted(scenario.equipment, key=lambda e: e.schematic_index)
        target = package.ground_truth.correct_answer
        other = next(item.id for item in order if item.id != target)
        swapped_ids = [other if item.id == target else target if item.id == other else item.id for item in order]
        updated = [
            item.model_copy(update={"schematic_index": swapped_ids.index(item.id)})
            for item in scenario.equipment
        ]
        mutations.append(
            (_replace_equipment(scenario, updated), f"swapped schematic positions of {target} and {other}")
        )
        return mutations

    if template == "vibration_with_maintenance":
        # The template requires at least two maintained machines, so moving the note to a
        # machine that is not already in the queue would leave only one and invalidate the
        # question. Add a second note instead, and raise that machine's vibration above the
        # current maximum so the answer is guaranteed to move rather than merely possibly.
        maintained = {note.equipment_id for note in scenario.maintenance}
        candidates = [e.id for e in scenario.equipment if e.id not in maintained]
        if candidates:
            from ..schemas import MaintenanceNote, Severity

            new_id = candidates[0]
            current_max = max(
                (e.readings[Metric.VIBRATION] for e in scenario.equipment if e.id in maintained),
                default=0.0,
            )
            new_value = round(current_max * 1.5 + 1.0, 1)
            notes = [
                *scenario.maintenance,
                MaintenanceNote(
                    equipment_id=new_id,
                    note="Scheduled inspection",
                    due_in_days=7,
                    severity=Severity.INFO,
                ),
            ]
            mutated = scenario.model_copy(update={"maintenance": notes})
            mutated = _with_reading(mutated, new_id, Metric.VIBRATION, new_value)
            mutations.append(
                (
                    mutated,
                    f"added {new_id} to the maintenance queue with vibration {new_value}",
                )
            )
        return mutations

    if template in {"alarm_equipment", "alarm_line", "alarm_temperature"}:
        critical = [a for a in scenario.alarms if a.severity.value == "CRITICAL"]
        if critical:
            current = critical[0].equipment_id
            others = [e.id for e in scenario.equipment if e.id != current]
            if others:
                alarms = [
                    alarm.model_copy(update={"equipment_id": others[0]})
                    if alarm.equipment_id == current
                    else alarm
                    for alarm in scenario.alarms
                ]
                mutations.append(
                    (
                        scenario.model_copy(update={"alarms": alarms}),
                        f"reassigned the critical alarm from {current} to {others[0]}",
                    )
                )
        return mutations

    if template == "production_leader":
        if len(scenario.production) >= 2:
            ranked = sorted(scenario.production, key=lambda p: p.units_produced, reverse=True)
            top, second = ranked[0], ranked[1]
            production = [
                line.model_copy(update={"units_produced": second.units_produced // 2})
                if line.line == top.line
                else line
                for line in scenario.production
            ]
            mutations.append(
                (
                    scenario.model_copy(update={"production": production}),
                    f"reduced {top.line} output below {second.line}",
                )
            )
        return mutations

    if template in {"anomaly_equipment", "anomaly_displayed", "anomaly_implied"}:
        if scenario.anomalies:
            from ..schemas import Status

            target = scenario.anomalies[0].equipment_id
            others = [e for e in scenario.equipment if e.id != target]
            if others:
                # Move the inconsistency to a different machine. The status must be a Status
                # enum, not a string: the schema validates it and a string fails at render.
                updated = []
                for item in scenario.equipment:
                    if item.id == target:
                        updated.append(
                            item.model_copy(update={"status": scenario.derived_status(item)})
                        )
                    elif item.id == others[0].id:
                        implied = scenario.derived_status(item)
                        flipped = (
                            Status.CRITICAL if implied is not Status.CRITICAL else Status.NORMAL
                        )
                        updated.append(item.model_copy(update={"status": flipped}))
                    else:
                        updated.append(item)
                anomalies = [
                    scenario.anomalies[0].model_copy(
                        update={
                            "equipment_id": others[0].id,
                            "description": f"{others[0].id} displays a status that contradicts its readings",
                        }
                    )
                ]
                mutations.append(
                    (
                        scenario.model_copy(update={"equipment": updated, "anomalies": anomalies}),
                        f"moved the injected inconsistency from {target} to {others[0].id}",
                    )
                )
        return mutations

    # Metric-comparison templates: swap the leader.
    if template in {"exceeds_critical", "warning_band"}:
        target = package.ground_truth.correct_answer
        other = next(e.id for e in scenario.equipment if e.id != target)
        threshold = scenario.thresholds[metric]
        mutated = scenario
        for item in scenario.equipment:
            value = round(threshold.warning * 0.5, 1)
            if item.id == other:
                value = round(threshold.critical + 2, 1) if template == "exceeds_critical" else round((threshold.warning + threshold.critical) / 2, 1)
            mutated = _with_reading(mutated, item.id, metric, value)
        return [(mutated, f"moved the unique {metric.value} threshold condition from {target} to {other}")]
    if template in {"highest_metric", "exceeds_critical", "warning_band", "largest_trend",
                    "highest_chart_current", "decreasing_series"}:
        ranked = sorted(scenario.equipment, key=lambda e: e.readings[metric], reverse=True)
        if len(ranked) >= 2:
            top, second = ranked[0], ranked[1]
            low = round(second.readings[metric] * 0.6, 1)
            high = round(top.readings[metric] * 1.4, 1)
            mutated = _with_reading(scenario, top.id, metric, low)
            mutated = _with_reading(mutated, second.id, metric, high)
            mutations.append(
                (
                    mutated,
                    f"swapped the {metric.value} leader from {top.id} to {second.id}",
                )
            )
        return mutations

    if template == "exact_reading" and equipment_id is not None:
        item = scenario.equipment_by_id(equipment_id)
        new_value = round(item.readings[metric] * 1.5 + 2.0, 1)
        mutations.append(
            (
                _with_reading(scenario, equipment_id, metric, new_value),
                f"changed {equipment_id} {metric.value} from {item.readings[metric]} to {new_value}",
            )
        )
        return mutations

    if template == "status_inconsistent":
        inconsistent = [
            e for e in scenario.equipment if scenario.derived_status(e) is not e.status
        ]
        if inconsistent:
            target = inconsistent[0]
            updated = [
                item.model_copy(update={"status": scenario.derived_status(item)})
                if item.id == target.id
                else item
                for item in scenario.equipment
            ]
            mutations.append(
                (
                    _replace_equipment(scenario, updated),
                    f"made {target.id}'s displayed status agree with its readings",
                )
            )
        return mutations

    return mutations


def answer_invariant_mutations(
    scenario: Scenario, package: TaskPackage
) -> list[tuple[Scenario, str]]:
    """Mutations that should *not* change this task's answer.

    These change evidence the question does not read. If the answer moves, the question is
    responding to something other than its own evidence, which is a defect.
    """
    template = package.ground_truth.template
    metric = _metric_of(package)
    equipment_id = _equipment_of(package)
    mutations: list[tuple[Scenario, str]] = []
    # Efficiency is painted but no question except production_leader uses even
    # production output. This preserves anomaly/status preconditions as well.
    if template != "production_leader" and scenario.production:
        production = [line.model_copy(update={"efficiency_pct": round(line.efficiency_pct * 0.9, 1)})
                      if index == 0 else line for index, line in enumerate(scenario.production)]
        mutations.append((scenario.model_copy(update={"production": production}), "changed an unrelated production line's efficiency"))

    # Change a metric the question does not read, on a machine it does not name.
    other_metrics = [m for m in METRICS if m is not metric]
    if other_metrics:
        target = next(
            (e for e in scenario.equipment if e.id != equipment_id),
            scenario.equipment[0],
        )
        chosen = other_metrics[0]
        new_value = round(target.readings[chosen] * 1.15 + 0.5, 1)
        mutations.append(
            (
                _with_reading(scenario, target.id, chosen, new_value),
                f"changed unrelated {target.id} {chosen.value} to {new_value}",
            )
        )

    # Add an informational alarm that names no equipment the question depends on.
    if template not in {"alarm_equipment", "alarm_line", "alarm_temperature"}:
        from ..schemas import Alarm, Severity

        spare = next((e for e in scenario.equipment if e.id != equipment_id), None)
        if spare is not None:
            alarms = [
                *scenario.alarms,
                Alarm(
                    equipment_id=spare.id,
                    severity=Severity.INFO,
                    message="Routine inspection logged",
                    metric=None,
                ),
            ]
            mutations.append(
                (
                    scenario.model_copy(update={"alarms": alarms}),
                    f"added an informational alarm for {spare.id}",
                )
            )

    # Change a production line the question does not read.
    if template != "production_leader" and scenario.production:
        production = [
            line.model_copy(update={"efficiency_pct": round(line.efficiency_pct * 0.9, 1)})
            if index == 0
            else line
            for index, line in enumerate(scenario.production)
        ]
        mutations.append(
            (
                scenario.model_copy(update={"production": production}),
                "changed an unrelated production line's efficiency",
            )
        )

    return mutations
