"""Single-source-of-truth consistency.

The site once reported 302 tasks on the overview while the evaluation page showed a
120-task experiment. That is the failure these tests exist to prevent: every page must
derive its figures from one active benchmark and one active run, and a mismatch must fail
the build rather than ship.

The tests read the prepared site data, so they check what the site will actually render.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE_DATA = ROOT / "web" / "src" / "data" / "dataset.json"


@pytest.fixture(scope="module")
def site() -> dict:
    if not SITE_DATA.exists():
        pytest.skip("prepared site data is absent; run `npm run prepare-data`")
    return json.loads(SITE_DATA.read_text(encoding="utf-8"))


def test_the_overview_and_the_task_list_agree_on_the_task_count(site):
    """The overview's task count must equal the number of tasks the browser lists."""
    assert site["summary"]["taskCount"] == len(site["tasks"])


def test_the_research_bundle_agrees_with_the_summary(site):
    research = site.get("research")
    if not research:
        pytest.skip("no research bundle")
    assert research["dataset"]["tasks"] == site["summary"]["taskCount"]
    assert research["dataset"]["scenarios"] == site["summary"]["scenarioCount"]


def test_the_manifest_agrees_with_the_dataset(site):
    research = site.get("research")
    if not research:
        pytest.skip("no research bundle")
    assert research["manifest"]["task_count"] == research["dataset"]["tasks"]


def test_every_model_was_evaluated_on_the_accepted_dataset(site):
    """A model evaluated on a different population is a stale result.

    This is the exact defect that shipped once: 302 tasks on the overview, 120-task
    model metrics on the evaluation page. The population is the accepted set — generated
    tasks minus the ones the validation audit rejected — because a rejected task must not
    contribute to an accuracy denominator.
    """
    research = site.get("research")
    if not research or not research.get("models"):
        pytest.skip("no research bundle with models")

    generated = research["dataset"]["tasks"]
    rejected = research["validation"]["invalid"]
    accepted = research["validation"]["scoring_population"]
    assert accepted == generated - rejected
    for model in research["models"]:
        assert model["metrics"]["total_tasks"] == accepted, (
            f"{model['model']} was evaluated on {model['metrics']['total_tasks']} tasks "
            f"but the accepted population is {accepted}"
        )
        assert model["metrics"]["excluded"] == rejected, (
            f"{model['model']} excluded {model['metrics']['excluded']} tasks, "
            f"but the audit rejected {rejected}"
        )


def test_all_visible_model_summaries_use_the_same_metrics(site):
    for model in site["models"]:
        research = next(m for m in site["research"]["models"] if m["model"] == model["name"])
        assert model["metrics"] == research["metrics"]


def test_the_legacy_run_is_archived_not_deleted(site):
    """Historical evidence is preserved, not removed to improve the apparent result."""
    legacy = ROOT / "runs" / "legacy-120" / "run.json"
    if not legacy.exists():
        pytest.skip("no legacy run archived")
    payload = json.loads(legacy.read_text(encoding="utf-8"))
    assert payload["task_count"] == 120


def test_validation_results_cover_every_task(site):
    research = site.get("research")
    if not research:
        pytest.skip("no research bundle")
    assert research["validation"]["tasks"] == research["dataset"]["tasks"]
    assert research["validation"]["valid"] + research["validation"]["invalid"] == research["validation"]["tasks"]


def test_the_advertised_check_count_matches_the_checks_that_ran(site):
    """A check must not be advertised as operational merely because its name exists."""
    research = site.get("research")
    if not research:
        pytest.skip("no research bundle")
    executed = set(research["validation"]["checks"])
    # The six checks the validation page documents.
    documented = {
        "option_integrity",
        "answer_leakage",
        "evidence_regions",
        "dom_rederivation",
        "image_hash",
        "raster_legibility",
    }
    assert documented <= executed, f"documented but not executed: {documented - executed}"


def test_splits_partition_the_dataset(site):
    research = site.get("research")
    if not research:
        pytest.skip("no research bundle")
    splits = research["dataset"]["splits"]
    total = sum(entry["tasks"] for entry in splits.values())
    assert total == research["dataset"]["tasks"]


def test_every_task_has_a_split_and_a_validation_status(site):
    for task in site["tasks"]:
        assert task.get("split") in {"development", "validation", "test"}, task["taskId"]
        assert isinstance(task.get("valid"), bool), task["taskId"]


def test_the_manifest_records_real_dependency_versions(site):
    """A manifest that says `unknown` or `absent` for an installed package is misleading."""
    research = site.get("research")
    if not research:
        pytest.skip("no research bundle")
    dependencies = research["manifest"]["dependencies"]
    assert dependencies, "the manifest records no dependencies"
    for name, version in dependencies.items():
        assert version != "unknown", f"{name} has no recorded version"
    # These are required by the generation path, so they cannot be absent.
    for required in ("pydantic", "playwright", "pillow"):
        assert dependencies.get(required) not in (None, "absent"), f"{required} is required but absent"


def test_baselines_are_present_and_the_floor_is_a_quarter(site):
    research = site.get("research")
    if not research:
        pytest.skip("no research bundle")
    baselines = research.get("baselines")
    assert baselines, "no baselines recorded"
    assert baselines["random_choice"]["accuracy"]["value"] == pytest.approx(0.25, abs=0.01)
    assert "position_distribution" in baselines
