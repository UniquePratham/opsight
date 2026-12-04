import json

import pytest

from opsight.dataset import write_package
from opsight.evaluation.protected import score_submission
from test_evaluation import _package, _prediction
from opsight.schemas import PredictionStatus


def test_prediction_is_committed_before_any_reference_is_read(tmp_path, monkeypatch):
    from opsight.evaluation import protected

    submission = tmp_path / "submission.jsonl"
    submission.write_text(_prediction(PredictionStatus.CORRECT, "P-204").model_dump_json())
    output = tmp_path / "scoring"
    def read_after_commit(path):
        assert (output / "received.jsonl").exists()
        return _package()
    monkeypatch.setattr(protected, "read_package", read_after_commit)
    result = score_submission(tmp_path / "private", submission, output)
    assert result["metrics"]["correct"] == 1
    with pytest.raises(FileExistsError):
        score_submission(tmp_path / "private", submission, output)


def test_local_evaluator_can_score_a_withheld_reference(tmp_path):
    write_package(_package(), tmp_path / "private" / "tasks")
    submission = tmp_path / "submission.jsonl"
    submission.write_text(_prediction(PredictionStatus.CORRECT, "M-102").model_dump_json())
    result = score_submission(tmp_path / "private", submission, tmp_path / "scoring")
    assert result["metrics"]["incorrect"] == 1
    assert json.loads((tmp_path / "scoring" / "scored.json").read_text())["metrics"]["accuracy"]["value"] == 0
