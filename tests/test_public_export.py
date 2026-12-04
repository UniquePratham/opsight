"""Exercise the actual export, rather than hiding answers in the component tree."""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_heldout_records_have_no_answer_material():
    subprocess.run(["node", str(ROOT / "web" / "scripts" / "prepare-data.mjs")], cwd=ROOT, check=True)
    data = json.loads((ROOT / "web" / "src" / "data" / "dataset.json").read_text(encoding="utf-8"))
    tests = [t for t in data["tasks"] if t["split"] == "test"]
    assert tests
    for task in tests:
        assert not {"answer", "trace", "evidence", "seed", "difficultyScore"} & task.keys(), task["taskId"]
        path = ROOT / "web" / "public" / "inputs" / "tasks" / f"{task['taskId']}.json"
        public = json.loads(path.read_text(encoding="utf-8"))
        assert set(public) == {"task_id", "image", "question", "options", "family", "split"}
    for model in data["models"]:
        assert "confusion" not in model["metrics"]
    assert all("answer" in t for t in data["tasks"] if t["split"] != "test")
    reports = ROOT / "web" / "public" / "reports"
    for name in ("metrics.json", "predictions.csv", "predictions.jsonl", "validation.json",
                 "counterfactuals.json", "failures.json", "benchmark_manifest.json",
                 "split-manifest.json", "review-queue.json", "research.html"):
        assert (reports / name).is_file(), name
    predictions = [json.loads(line) for line in (reports / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(predictions) == sum(model["metrics"]["recorded"] for model in data["models"])
    protected = {task["taskId"] for task in tests}
    for prediction in predictions:
        if prediction["task_id"] in protected:
            assert prediction["predicted_answer"] is None
            assert prediction["reference_answer"] is None
            assert prediction["status"] not in ("correct", "incorrect")
