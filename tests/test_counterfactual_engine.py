"""Counterfactual engine: both directions, per template.

The claim being tested is two-sided. A question is genuinely visual only if changing the
evidence it reads changes the answer, *and* changing evidence it does not read leaves the
answer alone. A one-sided test cannot distinguish a question that reads its evidence from
one that happens to correlate with it.
"""

from __future__ import annotations

import pytest

from opsight.generator import GenerationRequest, generate_scenario
from opsight.schemas import Complexity, Layout, Metric, Resolution, Theme
from opsight.validation.counterfactual_engine import (
    CounterfactualCase,
    CounterfactualKind,
    CounterfactualOutcome,
    CounterfactualReport,
    answer_changing_mutations,
    answer_invariant_mutations,
)


def _scenario(seed: int = 42, anomaly: bool = True):
    return generate_scenario(
        GenerationRequest(
            scenario_id="OPS-0001",
            seed=seed,
            layout=Layout.MULTI_COLUMN,
            theme=Theme.DARK,
            complexity=Complexity.MODERATE,
            resolution=Resolution(width=1600, height=900),
            inject_anomaly=anomaly,
        )
    )


def _package(scenario, template: str, family: str, answer: str, evidence: list[str]):
    """A minimal package carrying only what the mutation chooser reads."""
    from opsight.schemas import (
        AnswerType,
        Difficulty,
        EvidenceDocument,
        EvidenceRegion,
        Family,
        GroundTruth,
        RenderManifest,
        Task,
        TaskManifest,
        TaskPackage,
    )

    task = Task(
        task_id="OPS-0001-T01",
        scenario_id=scenario.scenario_id,
        family=Family(family),
        template=template,
        question="q",
        options=["a", "b", "c", "d"],
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=Difficulty.HARD,
        image_path="image.png",
        layout=scenario.layout,
        theme=scenario.theme,
        complexity=scenario.complexity,
        resolution=scenario.resolution,
    )
    return TaskPackage(
        task=task,
        ground_truth=GroundTruth(
            task_id=task.task_id,
            scenario_id=scenario.scenario_id,
            correct_answer=answer,
            canonical_answer=answer.lower(),
            calculation_trace=[],
            difficulty=Difficulty.HARD,
            family=Family(family),
            template=template,
        ),
        evidence=EvidenceDocument(
            task_id=task.task_id,
            scenario_id=scenario.scenario_id,
            evidence_regions=[
                EvidenceRegion(element_id=e, bbox_normalized=(0.1, 0.1, 0.2, 0.2), description="")
                for e in evidence
            ],
            required_elements=evidence,
        ),
        manifest=TaskManifest(
            task_id=task.task_id,
            scenario_id=scenario.scenario_id,
            seed=scenario.seed,
            generator_version="1.0.0",
            renderer_version="1.0.0",
            image_sha256="0" * 64,
            config_hash="abc",
            timestamp="2026-01-01T00:00:00",
        ),
        render_manifest=RenderManifest(
            scenario_id=scenario.scenario_id,
            layout=scenario.layout,
            theme=scenario.theme,
            resolution=scenario.resolution,
            elements=[],
            image_sha256="0" * 64,
            image_path="image.png",
        ),
    )


def test_answer_changing_mutations_target_the_read_metric():
    scenario = _scenario()
    top = max(scenario.equipment, key=lambda e: e.readings[Metric.VIBRATION])
    package = _package(
        scenario,
        "highest_metric",
        "ocr_identification",
        top.id,
        [f"equip-{e.id}-vibration" for e in scenario.equipment],
    )

    mutations = answer_changing_mutations(scenario, package)
    assert mutations, "a metric-comparison template must offer a mutation"

    mutated, description = mutations[0]
    # The mutation must actually change the vibration readings, not some other metric.
    before = {e.id: e.readings[Metric.VIBRATION] for e in scenario.equipment}
    after = {e.id: e.readings[Metric.VIBRATION] for e in mutated.equipment}
    assert before != after
    assert "vibration" in description


def test_answer_invariant_mutations_leave_the_read_metric_alone():
    scenario = _scenario()
    top = max(scenario.equipment, key=lambda e: e.readings[Metric.VIBRATION])
    package = _package(
        scenario,
        "highest_metric",
        "ocr_identification",
        top.id,
        [f"equip-{e.id}-vibration" for e in scenario.equipment],
    )

    mutations = answer_invariant_mutations(scenario, package)
    assert mutations, "an invariant mutation must be available"

    for mutated, _description in mutations:
        # The vibration readings the question reads must be untouched.
        before = {e.id: e.readings[Metric.VIBRATION] for e in scenario.equipment}
        after = {e.id: e.readings[Metric.VIBRATION] for e in mutated.equipment}
        assert before == after


def test_schematic_mutation_changes_the_answer_position_without_changing_members():
    scenario = _scenario()
    order = [e.id for e in sorted(scenario.equipment, key=lambda e: e.schematic_index)]
    package = _package(
        scenario,
        "schematic_position",
        "spatial_layout",
        order[1],
        ["schematic", f"schematic-node-{order[1]}"],
    )

    mutations = answer_changing_mutations(scenario, package)
    mutated, _ = mutations[0]
    new_order = [e.id for e in sorted(mutated.equipment, key=lambda e: e.schematic_index)]
    assert new_order[1] != order[1]
    assert set(new_order) == set(order)


def test_maintenance_mutation_preserves_the_two_machine_precondition():
    """The template needs at least two maintained machines; the mutation must keep that."""
    scenario = _scenario()
    maintained = {note.equipment_id for note in scenario.maintenance}
    package = _package(
        scenario,
        "vibration_with_maintenance",
        "cross_panel",
        next(iter(maintained)),
        ["panel-maintenance", *[f"equip-{e.id}-vibration" for e in scenario.equipment]],
    )

    mutations = answer_changing_mutations(scenario, package)
    assert mutations
    mutated, _ = mutations[0]
    assert len(mutated.maintenance) >= 2


def test_anomaly_mutation_uses_a_status_enum():
    """A string status fails schema validation at render time."""
    scenario = _scenario(anomaly=True)
    if not scenario.anomalies:
        pytest.skip("this seed produced no anomaly")
    package = _package(
        scenario,
        "anomaly_equipment",
        "anomaly_detection",
        scenario.anomalies[0].equipment_id,
        [f"equip-{scenario.anomalies[0].equipment_id}-status", "panel-thresholds"],
    )

    mutations = answer_changing_mutations(scenario, package)
    assert mutations
    mutated, _ = mutations[0]
    # Re-validating the mutated scenario proves the statuses are the right type.
    from opsight.schemas import Scenario

    Scenario.model_validate(mutated.model_dump())


def test_report_counts_invalid_separately_from_success():
    """A mutation that invalidates the template is never a success."""
    report = CounterfactualReport()
    report.add(
        CounterfactualCase(
            task_id="T1",
            template="t",
            family="ocr_identification",
            kind=CounterfactualKind.ANSWER_CHANGING,
            outcome=CounterfactualOutcome.INVALID,
            original_answer="a",
            counterfactual_answer="",
            mutation="m",
        )
    )
    report.add(
        CounterfactualCase(
            task_id="T2",
            template="t",
            family="ocr_identification",
            kind=CounterfactualKind.ANSWER_CHANGING,
            outcome=CounterfactualOutcome.CHANGED,
            original_answer="a",
            counterfactual_answer="b",
            mutation="m",
        )
    )

    stats = report.statistics()
    assert stats["answer_changing_requested"] == 2
    assert stats["answer_changing_succeeded"] == 1
    assert stats["invalid"] == 1
    assert stats["answer_changing_rate"] == pytest.approx(0.5)


def test_invariant_success_means_unchanged():
    case = CounterfactualCase(
        task_id="T1",
        template="t",
        family="chart_trend",
        kind=CounterfactualKind.ANSWER_INVARIANT,
        outcome=CounterfactualOutcome.UNCHANGED,
        original_answer="a",
        counterfactual_answer="a",
        mutation="m",
    )
    assert case.succeeded is True

    changed = CounterfactualCase(
        task_id="T1",
        template="t",
        family="chart_trend",
        kind=CounterfactualKind.ANSWER_INVARIANT,
        outcome=CounterfactualOutcome.FAILED,
        original_answer="a",
        counterfactual_answer="b",
        mutation="m",
    )
    assert changed.succeeded is False


def test_by_family_reports_every_family_that_ran():
    report = CounterfactualReport()
    for family in ("ocr_identification", "chart_trend"):
        report.add(
            CounterfactualCase(
                task_id=f"T-{family}",
                template="t",
                family=family,
                kind=CounterfactualKind.ANSWER_CHANGING,
                outcome=CounterfactualOutcome.CHANGED,
                original_answer="a",
                counterfactual_answer="b",
                mutation="m",
            )
        )

    by_family = report.by_family()
    assert set(by_family) == {"ocr_identification", "chart_trend"}
    assert by_family["ocr_identification"]["answer_changing_succeeded"] == 1
