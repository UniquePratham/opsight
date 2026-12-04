"""Regression tests for the submission-readiness invariants.

Each test encodes a defect that shipped once, so the same class of error fails the build
rather than reaching a judge.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "reports" / "release"
PUBLIC = RELEASE / "public"


def _research() -> dict:
    path = RELEASE / "research" / "research.json"
    if not path.exists():
        pytest.skip("no release research bundle")
    return json.loads(path.read_text(encoding="utf-8"))


def test_population_arithmetic_is_consistent():
    """Generated = accepted + rejected, and every model scores the accepted set."""
    research = _research()
    generated = research["dataset"]["tasks"]
    rejected = research["validation"]["invalid"]
    accepted = research["validation"]["scoring_population"]
    assert accepted == generated - rejected
    for model in research["models"]:
        metrics = model["metrics"]
        assert metrics["total_tasks"] == accepted
        assert metrics["excluded"] == rejected
        assert sum(metrics["status_counts"].values()) == generated


def test_no_page_claims_requested_tasks_are_the_scored_population():
    """The overview once said "309 requested per model" while scoring 304."""
    offenders = []
    for path in (ROOT / "web" / "src").rglob("*.tsx"):
        text = path.read_text(encoding="utf-8")
        if re.search(r"requested per model", text):
            offenders.append(str(path.relative_to(ROOT)))
    assert not offenders, offenders


def test_below_chance_is_not_claimed_when_the_interval_includes_chance():
    """A 17.4% result with a 10.2-28.0% interval does not establish below-chance."""
    research = _research()
    fresh = next(
        (run for run in json.loads((RELEASE / "report.json").read_text(encoding="utf-8")).get("frontier_runs", [])
         if run["label"] == "fresh-heldout-002"),
        None,
    )
    if fresh is None:
        pytest.skip("no fresh held-out run")
    interval_includes_chance = fresh["accuracy"]["ci_low"] <= 0.25 <= fresh["accuracy"]["ci_high"]
    assert interval_includes_chance, "the interval no longer includes chance; update the copy"
    for path in list((ROOT / "web" / "src").rglob("*.tsx")) + list((ROOT / "docs").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        assert "below the 25% random-choice reference" not in text, path
        assert "below chance" not in text.lower(), path


def test_split_manifest_proves_heldout_disjointness():
    """Zero shared scenarios, images or task IDs is a measured claim, not an assertion."""
    path = PUBLIC / "split-manifest.json"
    if not path.exists():
        pytest.skip("no split manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    audit = manifest["overlap_audit"]
    for key in ("scenario_id", "image_sha256", "task_id"):
        assert audit[key]["shared"] == 0, (key, audit[key])
    assert manifest["heldout"]["tasks"] > 0
    assert manifest["heldout"]["generation"]["disclosure"]


def test_review_queue_never_labels_model_inspection_as_human():
    path = PUBLIC / "review-queue.json"
    if not path.exists():
        pytest.skip("no review queue")
    queue = json.loads(path.read_text(encoding="utf-8"))
    assert queue["human_reviewed"] == 0
    for task in queue["tasks"]:
        if task["reviewer_kind"] == "model":
            assert "model" in (task["reviewer"] or "")
        assert task["status"] in {"approved", "rejected", "needs_adjudication", "pending"}


def test_review_queue_publishes_no_reference_answers():
    """The review export must not leak an answer for a withheld task."""
    path = PUBLIC / "review-queue.json"
    if not path.exists():
        pytest.skip("no review queue")
    queue = json.loads(path.read_text(encoding="utf-8"))
    for task in queue["tasks"]:
        assert "answer" not in task
        assert "trace" not in task


def test_reports_landing_page_exists_and_links_resolve():
    """`/reports/` returned 404 before this page existed."""
    page = ROOT / "web" / "src" / "app" / "reports" / "page.tsx"
    assert page.exists()
    text = page.read_text(encoding="utf-8")
    for artifact in ("metrics.json", "validation.json", "split-manifest.json", "review-queue.json"):
        assert artifact in text, artifact
