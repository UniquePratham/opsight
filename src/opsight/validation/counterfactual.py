"""Counterfactual pairs.

A question is genuinely visual only if changing the visual evidence changes the answer.  A
counterfactual pair renders the *same* scenario twice with one value altered, and asserts
that the reference answer changes accordingly.

The mutation is chosen from the task's own evidence, not from a fixed metric: a question
about vibration is mutated in vibration, a question about the schematic is mutated by
reordering the schematic.  That is what makes the check meaningful for every family rather
than only for the metric questions.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..questions import build_tasks
from ..renderer import render_scenario
from ..schemas import Metric, Scenario, TaskPackage
from .counterfactual_engine import (
    CounterfactualCase,
    CounterfactualKind,
    CounterfactualOutcome,
    CounterfactualReport,
    answer_changing_mutations,
    answer_invariant_mutations,
)


@dataclass(frozen=True)
class CounterfactualResult:
    task_id: str
    template: str
    original_answer: str
    counterfactual_answer: str
    changed: bool
    mutation: str

    def as_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "template": self.template,
            "original_answer": self.original_answer,
            "counterfactual_answer": self.counterfactual_answer,
            "changed": self.changed,
            "mutation": self.mutation,
        }


def _metric_from_evidence(package: TaskPackage) -> Metric | None:
    """Read the metric a task depends on from its own evidence element IDs."""
    for region in package.evidence.evidence_regions:
        for metric in Metric:
            if region.element_id.endswith(f"-{metric.value}"):
                return metric
    return None


def _swap_metric_leader(scenario: Scenario, metric: Metric) -> tuple[Scenario, str]:
    """Give the highest-reading machine a clearly lower value and raise another above it.

    The mutation is deliberately large (a 25% reduction and a 25% increase) so the intended
    answer change is unambiguous rather than a rounding artefact.
    """
    ranked = sorted(scenario.equipment, key=lambda e: e.readings[metric], reverse=True)
    if len(ranked) < 2:
        raise ValueError("need at least two equipment items to build a counterfactual")
    top, second = ranked[0], ranked[1]

    new_top_value = round(second.readings[metric] * 0.75, 1)
    new_second_value = round(top.readings[metric] * 1.25, 1)

    updated = []
    for item in scenario.equipment:
        if item.id == top.id:
            readings = dict(item.readings)
            readings[metric] = new_top_value
            updated.append(item.model_copy(update={"readings": readings}))
        elif item.id == second.id:
            readings = dict(item.readings)
            readings[metric] = new_second_value
            updated.append(item.model_copy(update={"readings": readings}))
        else:
            updated.append(item)

    history = {k: {m: list(v) for m, v in series.items()} for k, series in scenario.history.items()}
    for equipment_id, value in ((top.id, new_top_value), (second.id, new_second_value)):
        if metric in history.get(equipment_id, {}):
            history[equipment_id][metric][-1] = value

    mutated = scenario.model_copy(update={"equipment": updated, "history": history})
    return mutated, f"swapped the highest {metric.value} reading between {top.id} and {second.id}"


def _reverse_schematic(scenario: Scenario) -> tuple[Scenario, str]:
    """Reverse the schematic order, which changes every adjacency and position answer."""
    order = sorted(scenario.equipment, key=lambda e: e.schematic_index)
    reversed_ids = [item.id for item in reversed(order)]
    updated = [
        item.model_copy(update={"schematic_index": reversed_ids.index(item.id)})
        for item in scenario.equipment
    ]
    return scenario.model_copy(update={"equipment": updated}), "reversed the process schematic order"


def _move_maintenance(scenario: Scenario) -> tuple[Scenario, str]:
    """Move the maintenance note to a different machine, changing the cross-panel join."""
    if not scenario.maintenance:
        raise ValueError("scenario has no maintenance notes")
    current = scenario.maintenance[0].equipment_id
    candidates = [e.id for e in scenario.equipment if e.id != current]
    if not candidates:
        raise ValueError("no alternative equipment for the maintenance note")
    target = candidates[0]
    notes = [
        note.model_copy(update={"equipment_id": target}) if index == 0 else note
        for index, note in enumerate(scenario.maintenance)
    ]
    return (
        scenario.model_copy(update={"maintenance": notes}),
        f"moved the maintenance note from {current} to {target}",
    )


def _equipment_from_evidence(package: TaskPackage) -> str | None:
    """Read the equipment a task depends on from its own evidence element IDs."""
    for region in package.evidence.evidence_regions:
        match = region.element_id
        if match.startswith("equip-"):
            parts = match.split("-")
            if len(parts) >= 3:
                return "-".join(parts[1:-1])
    return None


def _perturb_equipment_reading(scenario: Scenario, equipment_id: str, metric: Metric) -> tuple[Scenario, str]:
    """Change one machine's reading by a large, unambiguous amount."""
    item = scenario.equipment_by_id(equipment_id)
    current = item.readings[metric]
    new_value = round(current * 1.35 + 1.0, 1)
    readings = dict(item.readings)
    readings[metric] = new_value
    updated = [
        e.model_copy(update={"readings": readings}) if e.id == equipment_id else e
        for e in scenario.equipment
    ]
    history = {k: {m: list(v) for m, v in series.items()} for k, series in scenario.history.items()}
    if metric in history.get(equipment_id, {}):
        history[equipment_id][metric][-1] = new_value
    return (
        scenario.model_copy(update={"equipment": updated, "history": history}),
        f"raised {equipment_id} {metric.value} from {current} to {new_value}",
    )


def _mutate_for(package: TaskPackage, scenario: Scenario) -> tuple[Scenario, str]:
    """Choose the mutation that actually changes this question's evidence."""
    template = package.ground_truth.template

    if template in {"schematic_neighbour", "schematic_position", "between_equipment"}:
        return _reverse_schematic(scenario)
    if template == "vibration_with_maintenance":
        return _move_maintenance(scenario)

    metric = _metric_from_evidence(package) or Metric.TEMPERATURE

    # A question about one machine's exact value must be mutated on that machine.
    if template == "exact_reading":
        equipment_id = _equipment_from_evidence(package)
        if equipment_id is not None:
            return _perturb_equipment_reading(scenario, equipment_id, metric)

    return _swap_metric_leader(scenario, metric)


def build_counterfactual(
    scenario: Scenario,
    package: TaskPackage,
    output_dir: Path,
) -> CounterfactualResult:
    """Render a mutated scenario and re-run the *same* template against it."""
    mutated, mutation = _mutate_for(package, scenario)

    mutated_dir = output_dir / f"{scenario.scenario_id}-cf-{package.task.task_id}"
    manifest = render_scenario(mutated, mutated_dir)

    result = build_tasks(
        mutated,
        manifest,
        tasks_per_scenario=1,
        families=(package.task.family,),
        templates=(package.ground_truth.template,),
        split="counterfactual",
    )
    match = next((p for p in result.packages if p.ground_truth.template == package.ground_truth.template), None)
    if match is None:
        reason = result.rejected[0][1] if result.rejected else "template produced no task"
        return CounterfactualResult(
            task_id=package.task.task_id,
            template=package.ground_truth.template,
            original_answer=package.ground_truth.correct_answer,
            counterfactual_answer="",
            changed=False,
            mutation=f"{mutation}; template no longer applicable ({reason})",
        )

    return CounterfactualResult(
        task_id=package.task.task_id,
        template=package.ground_truth.template,
        original_answer=package.ground_truth.correct_answer,
        counterfactual_answer=match.ground_truth.correct_answer,
        changed=match.ground_truth.correct_answer != package.ground_truth.correct_answer,
        mutation=mutation,
    )


# --------------------------------------------------------------------------------------
# Two-directional counterfactual experiments
# --------------------------------------------------------------------------------------
def run_counterfactual_experiment(
    scenario: Scenario,
    package: TaskPackage,
    output_dir: Path,
    *,
    max_attempts: int = 3,
    browser=None,
) -> list[CounterfactualCase]:
    """Run both directions for one task.

    Each candidate mutation is rendered and the *same* template is re-run against it. A
    mutation that makes the template inapplicable is recorded as ``invalid`` and the next
    candidate is tried, up to ``max_attempts``. A mutation that produces a valid task but
    does not move the answer as required is recorded as ``failed`` — that is a real finding
    about the question, not a reason to retry.
    """
    cases: list[CounterfactualCase] = []

    for kind, generator in (
        (CounterfactualKind.ANSWER_CHANGING, answer_changing_mutations),
        (CounterfactualKind.ANSWER_INVARIANT, answer_invariant_mutations),
    ):
        candidates = generator(scenario, package)
        if not candidates:
            cases.append(
                CounterfactualCase(
                    task_id=package.task.task_id,
                    template=package.ground_truth.template,
                    family=package.task.family.value,
                    kind=kind,
                    outcome=CounterfactualOutcome.EXHAUSTED,
                    original_answer=package.ground_truth.correct_answer,
                    counterfactual_answer="",
                    mutation="no mutation available for this template",
                    attempts=0,
                )
            )
            continue

        recorded = False
        for attempt, (mutated, description) in enumerate(candidates[:max_attempts], start=1):
            mutated_dir = output_dir / f"{scenario.scenario_id}-{kind.value}-{package.task.task_id}-{attempt}"
            try:
                manifest = render_scenario(mutated, mutated_dir, browser=browser)
                import json
                (mutated_dir / "scenario.json").write_text(mutated.model_dump_json(indent=2), encoding="utf-8")
            except Exception as exc:  # pragma: no cover - renderer failure
                cases.append(
                    CounterfactualCase(
                        task_id=package.task.task_id,
                        template=package.ground_truth.template,
                        family=package.task.family.value,
                        kind=kind,
                        outcome=CounterfactualOutcome.INVALID,
                        original_answer=package.ground_truth.correct_answer,
                        counterfactual_answer="",
                        mutation=f"{description}; render failed ({exc})",
                        attempts=attempt,
                    )
                )
                continue

            result = build_tasks(
                mutated,
                manifest,
                tasks_per_scenario=1,
                families=(package.task.family,),
                templates=(package.ground_truth.template,),
                split="counterfactual",
            )
            match = next(
                (p for p in result.packages if p.ground_truth.template == package.ground_truth.template),
                None,
            )
            if match is None:
                reason = result.rejected[0][1] if result.rejected else "template produced no task"
                cases.append(
                    CounterfactualCase(
                        task_id=package.task.task_id,
                        template=package.ground_truth.template,
                        family=package.task.family.value,
                        kind=kind,
                        outcome=CounterfactualOutcome.INVALID,
                        original_answer=package.ground_truth.correct_answer,
                        counterfactual_answer="",
                        mutation=f"{description}; template no longer applicable ({reason})",
                        attempts=attempt,
                    )
                )
                continue

            from .task_quality import validate_package, _recompute
            question_unchanged = match.task.question == package.task.question
            verdict = validate_package(match, mutated, crop_dir=mutated_dir / "crops")
            try:
                fixed_answer = _recompute(package.ground_truth.template, mutated.view(), scenario.view(), package)
            except (ValueError, KeyError):
                fixed_answer = None
            if not question_unchanged or not verdict.valid or fixed_answer != match.ground_truth.correct_answer:
                cases.append(CounterfactualCase(task_id=package.task.task_id, template=package.ground_truth.template,
                    family=package.task.family.value, kind=kind, outcome=CounterfactualOutcome.INVALID,
                    original_answer=package.ground_truth.correct_answer, counterfactual_answer=match.ground_truth.correct_answer,
                    mutation=f"{description}; fixed question or evidence verification failed", attempts=attempt,
                    question_unchanged=question_unchanged, task_valid=verdict.valid))
                continue

            original = package.ground_truth.correct_answer
            updated = match.ground_truth.correct_answer
            changed = updated != original

            if kind is CounterfactualKind.ANSWER_CHANGING:
                outcome = CounterfactualOutcome.CHANGED if changed else CounterfactualOutcome.FAILED
            else:
                outcome = CounterfactualOutcome.UNCHANGED if not changed else CounterfactualOutcome.FAILED

            cases.append(
                CounterfactualCase(
                    task_id=package.task.task_id,
                    template=package.ground_truth.template,
                    family=package.task.family.value,
                    kind=kind,
                    outcome=outcome,
                    original_answer=original,
                    counterfactual_answer=updated,
                    mutation=description,
                    attempts=attempt,
                    question_unchanged=question_unchanged,
                    task_valid=verdict.valid,
                    evidence_verified=True,
                    original_scenario=package.task.scenario_id,
                    mutated_scenario=str(mutated_dir / "scenario.json"),
                    image_sha256=manifest.image_sha256,
                )
            )
            recorded = True
            break

        if not recorded and not any(
            c.kind is kind and c.task_id == package.task.task_id for c in cases
        ):
            cases.append(
                CounterfactualCase(
                    task_id=package.task.task_id,
                    template=package.ground_truth.template,
                    family=package.task.family.value,
                    kind=kind,
                    outcome=CounterfactualOutcome.EXHAUSTED,
                    original_answer=package.ground_truth.correct_answer,
                    counterfactual_answer="",
                    mutation=f"no valid mutation in {max_attempts} attempts",
                    attempts=max_attempts,
                )
            )

    return cases
