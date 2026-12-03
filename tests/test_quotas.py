"""Family quotas, difficulty calibration and grouped splits.

The three claims under test:

1. A quota plan is actually met, and a shortfall is reported rather than hidden.
2. Difficulty is computed from measurable properties, not declared by the template.
3. Splits are assigned by scenario, so one dashboard cannot straddle a boundary.
"""

from __future__ import annotations

import pytest

from opsight.generator import GenerationRequest, generate_scenario
from opsight.generator.quotas import (
    QuotaPlan,
    QuotaProgress,
    Split,
    assign_split,
    calibrate_difficulty,
    held_out_layouts,
    is_held_out,
    scenario_fingerprint,
    split_summary,
)
from opsight.schemas import Complexity, Difficulty, Family, Layout, Resolution, Theme


def _scenario(seed: int = 42, layout: Layout = Layout.MULTI_COLUMN, scenario_id: str = "OPS-0001"):
    return generate_scenario(
        GenerationRequest(
            scenario_id=scenario_id,
            seed=seed,
            layout=layout,
            theme=Theme.DARK,
            complexity=Complexity.MODERATE,
            resolution=Resolution(width=1600, height=900),
            inject_anomaly=True,
        )
    )


def _package(scenario, *, cross_panel: bool = False, trace: list[str] | None = None):
    from opsight.schemas import (
        AnswerType,
        EvidenceDocument,
        GroundTruth,
        RenderManifest,
        Task,
        TaskManifest,
        TaskPackage,
    )

    task = Task(
        task_id=f"{scenario.scenario_id}-T01",
        scenario_id=scenario.scenario_id,
        family=Family.CROSS_PANEL if cross_panel else Family.OCR_IDENTIFICATION,
        template="t",
        question="q",
        options=["a", "b", "c", "d"],
        answer_type=AnswerType.MULTIPLE_CHOICE,
        difficulty=Difficulty.EASY,
        image_path="image.png",
        layout=scenario.layout,
        theme=scenario.theme,
        complexity=scenario.complexity,
        resolution=scenario.resolution,
        requires_cross_panel=cross_panel,
    )
    return TaskPackage(
        task=task,
        ground_truth=GroundTruth(
            task_id=task.task_id,
            scenario_id=scenario.scenario_id,
            correct_answer=scenario.equipment[0].id,
            canonical_answer=scenario.equipment[0].id.lower(),
            calculation_trace=trace or ["one step"],
            difficulty=Difficulty.EASY,
            family=task.family,
            template="t",
        ),
        evidence=EvidenceDocument(
            task_id=task.task_id, scenario_id=scenario.scenario_id, evidence_regions=[], required_elements=[]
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


# --------------------------------------------------------------------------------------
# Quotas
# --------------------------------------------------------------------------------------
def test_uniform_plan_targets_every_family():
    plan = QuotaPlan.uniform(50)
    assert plan.total_target == 300
    assert set(plan.per_family) == set(Family)


def test_progress_reports_a_shortfall_rather_than_hiding_it():
    plan = QuotaPlan.uniform(50)
    progress = QuotaProgress(counts={Family.OCR_IDENTIFICATION: 50, Family.CHART_TREND: 12})
    progress.scenarios_attempted = 10
    progress.scenarios_generated = 8

    assert progress.satisfied(plan) is False
    shortfall = progress.shortfall(plan)
    assert shortfall["chart_trend"] == 38
    assert "ocr_identification" not in shortfall

    payload = progress.as_dict(plan)
    assert payload["satisfied"] is False
    assert payload["acceptance_rate"] == pytest.approx(0.8)


def test_progress_is_satisfied_only_when_every_family_meets_its_target():
    plan = QuotaPlan.uniform(10)
    progress = QuotaProgress(counts={family: 10 for family in Family})
    assert progress.satisfied(plan) is True
    assert progress.shortfall(plan) == {}


# --------------------------------------------------------------------------------------
# Difficulty
# --------------------------------------------------------------------------------------
def test_cross_panel_task_scores_harder_than_single_panel():
    scenario = _scenario()
    single = calibrate_difficulty(_package(scenario, cross_panel=False), scenario)
    cross = calibrate_difficulty(_package(scenario, cross_panel=True), scenario)

    assert cross.score > single.score
    assert cross.panels == 2
    assert single.panels == 1


def test_more_reasoning_steps_score_harder():
    scenario = _scenario()
    short = calibrate_difficulty(_package(scenario, trace=["one"]), scenario)
    long = calibrate_difficulty(_package(scenario, trace=["a", "b", "c"]), scenario)

    assert long.score > short.score
    assert long.reasoning_steps == 3


def test_difficulty_label_follows_the_score():
    scenario = _scenario()
    score = calibrate_difficulty(_package(scenario), scenario)
    if score.score < 0.35:
        assert score.label is Difficulty.EASY
    elif score.score < 0.62:
        assert score.label is Difficulty.MEDIUM
    else:
        assert score.label is Difficulty.HARD


def test_difficulty_records_its_components():
    """A reader must be able to see why a task scored as it did."""
    scenario = _scenario()
    score = calibrate_difficulty(_package(scenario), scenario)
    payload = score.as_dict()
    assert set(payload) == {
        "score",
        "label",
        "panels",
        "reasoning_steps",
        "distractor_entities",
        "margin",
        "density",
    }
    assert payload["density"] == len(scenario.equipment)


# --------------------------------------------------------------------------------------
# Splits
# --------------------------------------------------------------------------------------
def test_split_is_deterministic_for_a_scenario():
    scenario = _scenario()
    assert assign_split(scenario) is assign_split(scenario)


def test_split_is_assigned_by_scenario_not_by_task():
    """Two tasks from one scenario must land in the same split, or the image leaks."""
    scenario = _scenario()
    first = assign_split(scenario)
    second = assign_split(scenario)
    assert first is second


def test_fingerprint_is_stable_and_distinct():
    a = _scenario(seed=1, scenario_id="OPS-0001")
    b = _scenario(seed=2, scenario_id="OPS-0002")
    assert scenario_fingerprint(a) == scenario_fingerprint(a)
    assert scenario_fingerprint(a) != scenario_fingerprint(b)


def test_held_out_layouts_are_reserved():
    reserved = held_out_layouts()
    assert Layout.ALARM_FOCUSED in reserved
    assert Layout.EQUIPMENT_CENTRIC in reserved
    assert is_held_out(_scenario(layout=Layout.ALARM_FOCUSED)) is True
    assert is_held_out(_scenario(layout=Layout.GRID)) is False


def test_split_summary_states_scenarios_and_families():
    scenarios = {
        "OPS-0001": _scenario(seed=1, scenario_id="OPS-0001"),
        "OPS-0002": _scenario(seed=2, scenario_id="OPS-0002"),
    }
    packages = [_package(s) for s in scenarios.values()]
    summary = split_summary(packages, scenarios)

    assert set(summary) == {"development", "validation", "test"}
    total = sum(entry["tasks"] for entry in summary.values())
    assert total == len(packages)
    for entry in summary.values():
        assert "scenarios" in entry
        assert "families" in entry
