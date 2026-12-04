"""Human review workflow.

The rules that matter: a reviewer cannot change a reference answer, a non-approval needs a
reason, and the review sample is seeded so the audit is reproducible.
"""

from __future__ import annotations

import pytest

from opsight.validation.review import (
    ReviewDecision,
    ReviewQueue,
    ReviewRecord,
    read_reviews,
    sample_for_review,
    write_reviews,
)


def test_approval_needs_no_reason():
    record = ReviewRecord(task_id="T001", reviewer="alice", decision=ReviewDecision.APPROVE)
    assert record.reason == ""
    assert record.decision is ReviewDecision.APPROVE


def test_a_flag_without_a_reason_is_rejected():
    """A flag with no reason is not actionable, so it cannot be recorded."""
    with pytest.raises(ValueError, match="requires a reason"):
        ReviewRecord(
            task_id="T001",
            reviewer="alice",
            decision=ReviewDecision.FLAG_AMBIGUITY,
            reason="   ",
        )


def test_a_rejection_without_a_reason_is_rejected():
    with pytest.raises(ValueError, match="requires a reason"):
        ReviewRecord(task_id="T001", reviewer="alice", decision=ReviewDecision.REJECT)


def test_a_reviewer_cannot_change_the_reference_answer():
    """The record has no field for an answer, so an edit is unrepresentable."""
    fields = set(ReviewRecord.model_fields)
    assert "correct_answer" not in fields
    assert "answer" not in fields
    assert fields == {
        "task_id",
        "reviewer",
        "decision",
        "reason",
        "reviewed_at",
        "dataset_fingerprint",
    }


def test_latest_decision_wins_but_history_is_kept():
    queue = ReviewQueue()
    queue.add(ReviewRecord(task_id="T001", reviewer="alice", decision=ReviewDecision.REJECT, reason="illegible"))
    queue.add(ReviewRecord(task_id="T001", reviewer="bob", decision=ReviewDecision.APPROVE))

    assert queue.latest_for("T001").reviewer == "bob"
    assert len(queue.records) == 2
    assert queue.statistics(1)["approved"] == 1
    assert queue.statistics(1)["rejected"] == 0


def test_statistics_state_their_denominator():
    queue = ReviewQueue()
    queue.add(ReviewRecord(task_id="T001", reviewer="a", decision=ReviewDecision.APPROVE))
    queue.add(ReviewRecord(task_id="T002", reviewer="a", decision=ReviewDecision.APPROVE))
    queue.add(ReviewRecord(task_id="T003", reviewer="a", decision=ReviewDecision.REJECT, reason="wrong evidence"))

    stats = queue.statistics(total_tasks=30)
    assert stats["total_tasks"] == 30
    assert stats["reviewed"] == 3
    assert stats["coverage"] == pytest.approx(0.1)
    assert stats["approved"] == 2
    assert stats["rejected"] == 1
    assert stats["acceptance_rate"] == pytest.approx(2 / 3)


def test_review_sample_is_seeded_and_reproducible():
    ids = [f"T{i:03d}" for i in range(100)]
    first = sample_for_review(ids, fraction=0.10, seed=42)
    second = sample_for_review(ids, fraction=0.10, seed=42)
    other = sample_for_review(ids, fraction=0.10, seed=7)

    assert first == second
    assert first != other
    assert len(first) == 10


def test_review_sample_always_includes_at_least_one():
    assert len(sample_for_review(["T001"], fraction=0.10)) == 1
    assert sample_for_review([], fraction=0.10) == []


def test_reviews_round_trip_through_disk(tmp_path):
    queue = ReviewQueue()
    queue.add(
        ReviewRecord(
            task_id="T001",
            reviewer="alice",
            decision=ReviewDecision.FLAG_LEGIBILITY,
            reason="value is 4px tall",
            dataset_fingerprint="abc123",
        )
    )
    path = write_reviews(queue, tmp_path / "reviews.json")
    loaded = read_reviews(path)

    assert len(loaded.records) == 1
    assert loaded.records[0].decision is ReviewDecision.FLAG_LEGIBILITY
    assert loaded.records[0].dataset_fingerprint == "abc123"


def test_missing_review_file_is_an_empty_queue(tmp_path):
    assert read_reviews(tmp_path / "absent.json").records == []


def test_regenerating_a_pack_cannot_erase_decisions(tmp_path):
    path = tmp_path / "reviews.json"
    queue = ReviewQueue([ReviewRecord(task_id="T001", reviewer="alice", decision=ReviewDecision.APPROVE)])
    write_reviews(queue, path)
    with pytest.raises(ValueError, match="append-only"):
        write_reviews(ReviewQueue(), path)
    assert len(read_reviews(path).records) == 1
