"""Mutation testing for the validation pipeline.

Each mutation deliberately breaks one piece of the pipeline in a copy, then asserts that
the validator *detects* the break.  A surviving mutation means the validator has a blind
spot, which is a real defect in the benchmark rather than in the code under test.

Mutations are applied to in-memory copies, so the pipeline itself is never modified.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..schemas import Metric, TaskPackage
from .task_quality import validate_package


@dataclass(frozen=True)
class Mutation:
    name: str
    description: str
    apply: Callable[[TaskPackage], TaskPackage]
    expected_codes: tuple[str, ...]


@dataclass(frozen=True)
class MutationResult:
    name: str
    detected: bool
    codes: list[str]
    expected_codes: tuple[str, ...]

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "detected": self.detected,
            "codes": self.codes,
            "expected_codes": list(self.expected_codes),
        }


def _swap_answer_option(package: TaskPackage) -> TaskPackage:
    """Replace the correct answer with a distractor, leaving the options untouched."""
    truth = package.ground_truth
    wrong = next(option for option in package.task.options if option != truth.correct_answer)
    return package.model_copy(update={"ground_truth": truth.model_copy(update={"correct_answer": wrong})})


def _duplicate_option(package: TaskPackage) -> TaskPackage:
    options = list(package.task.options)
    options[1] = options[0]
    return package.model_copy(update={"task": package.task.model_copy(update={"options": options})})


def _leak_answer(package: TaskPackage) -> TaskPackage:
    question = f"{package.task.question} (the answer is {package.ground_truth.correct_answer})"
    return package.model_copy(update={"task": package.task.model_copy(update={"question": question})})


def _drop_evidence(package: TaskPackage) -> TaskPackage:
    """Remove every evidence region, so the task declares no visible support at all."""
    evidence = package.evidence.model_copy(update={"evidence_regions": []})
    return package.model_copy(update={"evidence": evidence})


def _corrupt_evidence_bbox(package: TaskPackage) -> TaskPackage:
    regions = [
        region.model_copy(update={"bbox_normalized": (0.0, 0.0, 0.0, 0.0)})
        for region in package.evidence.evidence_regions
    ]
    return package.model_copy(update={"evidence": package.evidence.model_copy(update={"evidence_regions": regions})})


def _corrupt_image_hash(package: TaskPackage) -> TaskPackage:
    manifest = package.manifest.model_copy(update={"image_sha256": "0" * 64})
    return package.model_copy(update={"manifest": manifest})


def _corrupt_rendered_value(package: TaskPackage) -> TaskPackage:
    """Change the painted evidence the *answer* depends on.

    The mutation is template-aware, because different families read different parts of the
    page: a schematic question reads node order, a chart question reads plotted geometry, an
    alarm question reads the alarm row.  Corrupting a sensor reading for a schematic
    question would be a semantic no-op and would hide a real blind spot.
    """
    template = package.ground_truth.template
    answer = package.ground_truth.correct_answer

    if template in {"schematic_neighbour", "schematic_position", "between_equipment"}:
        return _corrupt_schematic(package, answer)
    if template in {"largest_trend", "highest_chart_current", "decreasing_series"}:
        return _corrupt_chart(package, answer)
    if template in {"alarm_equipment", "alarm_temperature", "alarm_line"}:
        return _corrupt_alarm(package, answer)
    return _corrupt_reading(package, answer)


def _corrupt_reading(package: TaskPackage, answer: str) -> TaskPackage:
    targets = [
        region.element_id
        for region in package.evidence.evidence_regions
        if region.element_id.startswith(f"equip-{answer}-")
    ]
    if not targets:
        targets = [
            region.element_id
            for region in package.evidence.evidence_regions
            if region.element_id.startswith("equip-") and region.element_id.count("-") >= 2
        ]
    if not targets:
        targets = [region.element_id for region in package.evidence.evidence_regions]
    return _replace_elements(package, targets, "0.1")


def _corrupt_schematic(package: TaskPackage, answer: str) -> TaskPackage:
    """Swap the answer's schematic node with the leftmost node.

    A swap is used rather than a move because the DOM view derives order from painted
    geometry: moving a node to the far right can leave its ordinal position unchanged when
    it was already last, which would make the mutation a no-op.
    """
    target = f"schematic-node-{answer}"
    nodes = [
        element
        for element in package.render_manifest.elements
        if element.element_id.startswith("schematic-node-")
    ]
    if len(nodes) < 2:
        return _corrupt_reading(package, answer)

    target_node = next((node for node in nodes if node.element_id == target), None)
    if target_node is None:
        return _corrupt_reading(package, answer)

    leftmost = min(nodes, key=lambda node: (node.bbox_normalized[1], node.bbox_normalized[0]))
    if leftmost.element_id == target:
        # The answer is already leftmost; swap with the rightmost instead.
        leftmost = max(nodes, key=lambda node: (node.bbox_normalized[1], node.bbox_normalized[0]))

    elements = []
    for element in package.render_manifest.elements:
        if element.element_id == target:
            elements.append(element.model_copy(update={"bbox_normalized": leftmost.bbox_normalized}))
        elif element.element_id == leftmost.element_id:
            elements.append(element.model_copy(update={"bbox_normalized": target_node.bbox_normalized}))
        else:
            elements.append(element)
    return package.model_copy(
        update={"render_manifest": package.render_manifest.model_copy(update={"elements": elements})}
    )


def _corrupt_chart(package: TaskPackage, answer: str) -> TaskPackage:
    """Flatten the answer's plotted series so it is no longer the extreme."""
    elements = []
    changed = False
    for element in package.render_manifest.elements:
        if element.kind != "chart" or not element.chart_series:
            elements.append(element)
            continue
        series = []
        for item in element.chart_series:
            if item.label == answer and item.points:
                # Push every point to the bottom of the plot area.
                points = [(x, 1e6) for x, _ in item.points]
                series.append(item.model_copy(update={"points": points}))
                changed = True
            else:
                series.append(item)
        elements.append(element.model_copy(update={"chart_series": series}))
    if not changed:
        return _corrupt_reading(package, answer)
    return package.model_copy(
        update={"render_manifest": package.render_manifest.model_copy(update={"elements": elements})}
    )


def _corrupt_alarm(package: TaskPackage, answer: str) -> TaskPackage:
    """Point the first alarm row at a different machine."""
    elements = []
    changed = False
    for element in package.render_manifest.elements:
        if not changed and element.element_id == "alarm-0-equipment":
            elements.append(element.model_copy(update={"text": "X-000"}))
            changed = True
        else:
            elements.append(element)
    if not changed:
        return _corrupt_reading(package, answer)
    return package.model_copy(
        update={"render_manifest": package.render_manifest.model_copy(update={"elements": elements})}
    )


def _replace_elements(package: TaskPackage, targets: list[str], text: str) -> TaskPackage:
    elements = []
    changed = False
    for element in package.render_manifest.elements:
        if not changed and element.element_id in targets:
            elements.append(element.model_copy(update={"text": text}))
            changed = True
        else:
            elements.append(element)
    return package.model_copy(
        update={"render_manifest": package.render_manifest.model_copy(update={"elements": elements})}
    )


MUTATIONS: tuple[Mutation, ...] = (
    Mutation(
        "answer_swapped",
        "Replace the reference answer with a distractor.",
        _swap_answer_option,
        ("answer_mismatch", "dom_answer_mismatch"),
    ),
    Mutation(
        "option_duplicated",
        "Duplicate one option so the option set is not unique.",
        _duplicate_option,
        ("option_duplicate",),
    ),
    Mutation(
        "answer_leaked",
        "Append the answer to the question text.",
        _leak_answer,
        ("answer_leak",),
    ),
    Mutation(
        "evidence_dropped",
        "Remove all but one evidence region.",
        _drop_evidence,
        ("evidence_missing",),
    ),
    Mutation(
        "evidence_degenerate",
        "Collapse every evidence bounding box to zero area.",
        _corrupt_evidence_bbox,
        ("evidence_degenerate",),
    ),
    Mutation(
        "image_hash_corrupted",
        "Corrupt the recorded image hash.",
        _corrupt_image_hash,
        ("image_hash_mismatch",),
    ),
    Mutation(
        "rendered_value_corrupted",
        "Change a painted reading the task depends on so the DOM disagrees with the scenario.",
        _corrupt_rendered_value,
        ("dom_answer_mismatch", "dom_unreadable", "dom_answer_unavailable"),
    ),
)


def run_mutations(package: TaskPackage, scenario) -> list[MutationResult]:
    """Apply every mutation and report whether the validator caught it."""
    results: list[MutationResult] = []
    for mutation in MUTATIONS:
        mutated = mutation.apply(package)
        try:
            validation = validate_package(mutated, scenario)
            codes = [issue.code for issue in validation.issues]
        except Exception as exc:  # a mutation that crashes the validator is still detected
            codes = [f"exception:{type(exc).__name__}"]
        detected = any(code in mutation.expected_codes for code in codes)
        results.append(
            MutationResult(
                name=mutation.name,
                detected=detected,
                codes=codes,
                expected_codes=mutation.expected_codes,
            )
        )
    return results


def mutation_summary(results: list[MutationResult]) -> dict:
    detected = sum(1 for result in results if result.detected)
    return {
        "total": len(results),
        "detected": detected,
        "survived": len(results) - detected,
        "coverage": detected / len(results) if results else None,
        "survivors": [result.name for result in results if not result.detected],
    }
