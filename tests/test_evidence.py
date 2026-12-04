"""Evidence and task-quality validation tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from opsight.questions import build_tasks
from opsight.renderer import render_scenario
from opsight.schemas import Metric
from opsight.validation.evidence import EvidenceError, view_from_manifest
from opsight.validation.task_quality import validate_package

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def rendered(scenario, tmp_path_factory):
    directory = tmp_path_factory.mktemp("evidence")
    manifest = render_scenario(scenario, directory)
    result = build_tasks(scenario, manifest, tasks_per_scenario=6)
    return scenario, manifest, result


def test_dom_view_recovers_every_equipment_reading(rendered):
    scenario, manifest, _ = rendered
    view = view_from_manifest(manifest)
    assert set(view.ids()) == set(scenario.view().ids())
    for equipment in scenario.equipment:
        recovered = view.by_id(equipment.id)
        for metric, value in equipment.readings.items():
            assert recovered.readings[metric] == pytest.approx(value, abs=0.05)


def test_dom_view_recovers_thresholds(rendered):
    scenario, manifest, _ = rendered
    view = view_from_manifest(manifest)
    for metric in Metric:
        assert view.thresholds[metric].warning == pytest.approx(scenario.thresholds[metric].warning, abs=0.05)
        assert view.thresholds[metric].critical == pytest.approx(scenario.thresholds[metric].critical, abs=0.05)


def test_dom_view_recovers_schematic_order(rendered):
    scenario, manifest, _ = rendered
    view = view_from_manifest(manifest)
    assert view.schematic_order == scenario.view().schematic_order


def test_dom_view_recovers_chart_series(rendered):
    scenario, manifest, _ = rendered
    view = view_from_manifest(manifest)
    for equipment_id, series in view.history.items():
        for metric, values in series.items():
            expected = scenario.history[equipment_id][metric]
            assert len(values) == len(expected)
            for actual, wanted in zip(values, expected):
                assert actual == pytest.approx(wanted, abs=0.6)


def test_dom_view_detects_the_injected_anomaly(rendered):
    scenario, manifest, _ = rendered
    view = view_from_manifest(manifest)
    if not scenario.anomalies:
        pytest.skip("fixture scenario has no anomaly")
    assert view.anomalies
    assert view.anomalies[0].equipment_id == scenario.anomalies[0].equipment_id


def test_dom_view_raises_when_thresholds_are_absent(rendered):
    _, manifest, _ = rendered
    stripped = manifest.model_copy(
        update={
            "elements": [
                element
                for element in manifest.elements
                if not element.element_id.startswith("threshold-")
            ]
        }
    )
    with pytest.raises(EvidenceError):
        view_from_manifest(stripped)


def test_every_generated_task_passes_validation(rendered):
    scenario, _, result = rendered
    for package in result.packages:
        validation = validate_package(package, scenario)
        assert validation.valid, [issue.model_dump() for issue in validation.errors]


def test_execution_registry_reports_actual_results_and_timestamps(rendered):
    from opsight.validation.registry import registry
    scenario, _, result = rendered
    verdict = validate_package(result.packages[0], scenario)
    assert {item["id"] for item in verdict.executions} == {item["id"] for item in registry()}
    assert all(item["executed_at"] and item["result"] in {"passed", "failed", "needs_review"} for item in verdict.executions)


def test_raster_read_failure_cannot_be_reported_as_valid(rendered, monkeypatch):
    from opsight.validation import raster
    scenario, _, result = rendered
    def broken(*args, **kwargs):
        raise OSError("unreadable raster")
    monkeypatch.setattr(raster, "validate_raster", broken)
    verdict = validate_package(result.packages[0], scenario)
    assert not verdict.valid
    assert next(e for e in verdict.executions if e["id"] == "raster_legibility")["result"] == "failed"


def test_covered_evidence_is_rejected_even_when_dom_text_exists(rendered, monkeypatch, tmp_path):
    from opsight.renderer import screenshot
    scenario, _, result = rendered
    original = screenshot.build_html
    monkeypatch.setattr(screenshot, "build_html", lambda s: original(s).replace("</body>", '<div style="position:fixed;inset:0;z-index:999999;background:white"></div></body>'))
    covered = render_scenario(scenario, tmp_path / "covered")
    package = result.packages[0].model_copy(update={"render_manifest": covered})
    verdict = validate_package(package, scenario)
    assert any(issue.code == "evidence_occluded" for issue in verdict.errors)


def test_validation_rejects_a_wrong_answer(rendered):
    """A swapped reference answer must be caught, and by the independent DOM check."""
    scenario, _, result = rendered
    package = result.packages[0]
    wrong = next(option for option in package.task.options if option != package.ground_truth.correct_answer)
    broken = package.model_copy(
        update={"ground_truth": package.ground_truth.model_copy(update={"correct_answer": wrong})}
    )
    validation = validate_package(broken, scenario)
    assert not validation.valid
    assert any(issue.code in {"answer_mismatch", "dom_answer_mismatch"} for issue in validation.errors)


def test_validation_rejects_a_leaked_answer(rendered):
    scenario, _, result = rendered
    package = result.packages[0]
    leaked = package.model_copy(
        update={
            "task": package.task.model_copy(
                update={"question": f"{package.task.question} Answer: {package.ground_truth.correct_answer}"}
            )
        }
    )
    validation = validate_package(leaked, scenario)
    assert not validation.valid
    assert any(issue.code == "answer_leak" for issue in validation.errors)


def test_validation_rejects_a_corrupted_image_hash(rendered):
    scenario, _, result = rendered
    package = result.packages[0]
    broken = package.model_copy(
        update={"manifest": package.manifest.model_copy(update={"image_sha256": "0" * 64})}
    )
    validation = validate_package(broken, scenario)
    assert not validation.valid
    assert any(issue.code == "image_hash_mismatch" for issue in validation.errors)


def test_validation_detects_a_dom_scenario_disagreement(rendered):
    """Changing a painted reading must be caught by the independent DOM re-derivation."""
    scenario, _, result = rendered
    package = next(
        (p for p in result.packages if p.ground_truth.template in {"highest_metric", "exceeds_critical"}),
        None,
    )
    if package is None:
        pytest.skip("no metric-comparison task in this sample")

    elements = []
    changed = False
    for element in package.render_manifest.elements:
        if not changed and element.element_id.startswith("equip-") and element.element_id.endswith("-temperature"):
            elements.append(element.model_copy(update={"text": "999.9"}))
            changed = True
        else:
            elements.append(element)
    broken = package.model_copy(
        update={"render_manifest": package.render_manifest.model_copy(update={"elements": elements})}
    )
    validation = validate_package(broken, scenario)
    assert not validation.valid
    assert any(issue.code in {"dom_answer_mismatch", "dom_unreadable"} for issue in validation.errors)
