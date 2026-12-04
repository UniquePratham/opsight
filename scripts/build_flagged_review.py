"""Build a review pack for exactly the tasks the audit flagged.

The general pack samples 30 tasks. This one is different: it contains every task whose
validation produced a review flag, so a reviewer can resolve the specific cases the audit
could not settle. It records no decision — a flag is a question, not an answer.
"""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from opsight.dataset import load_dataset, load_scenarios
from opsight.evaluation.manifest import dataset_fingerprint
from opsight.generator.quotas import assign_split, calibrate_difficulty
from opsight.validation.review import ReviewQueue, write_reviews
from opsight.validation.task_quality import validate_package

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "full"
RELEASE = ROOT / "reports" / "release"
OUTPUT = ROOT / "reports" / "review-flagged"


def main() -> int:
    research = json.loads((RELEASE / "research" / "research.json").read_text(encoding="utf-8"))
    flagged = {r["task_id"]: r for r in research["validation"]["results"] if r["review_required"]}
    packages = {p.task.task_id: p for p in load_dataset(DATASET / "tasks")}
    scenarios = load_scenarios(DATASET / "scenarios")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "images").mkdir(exist_ok=True)

    entries = []
    for task_id, result in sorted(flagged.items()):
        package = packages[task_id]
        scenario = scenarios[package.task.scenario_id]
        image = OUTPUT / "images" / f"{task_id}.png"
        shutil.copyfile(package.task.image_path, image)
        verdict = validate_package(package, scenario, crop_dir=OUTPUT / "crops")
        score = calibrate_difficulty(package, scenario)
        entries.append({
            "task_id": task_id,
            "scenario_id": package.task.scenario_id,
            "family": package.task.family.value,
            "template": package.task.template,
            "question": package.task.question,
            "options": list(package.task.options),
            "answer": package.ground_truth.correct_answer,
            "difficulty": package.task.difficulty.value,
            "difficulty_score": round(score.score, 2),
            "layout": package.task.layout.value,
            "theme": package.task.theme.value,
            "resolution": package.task.resolution.label,
            "split": assign_split(scenario).value,
            "image": str(image),
            "review_state": "pending",
            "flag_reasons": result["warnings"],
            "validation_errors": result["errors"],
            "legibility_checks": verdict.raster,
            "evidence_regions": [r.model_dump(mode="json") for r in package.evidence.evidence_regions],
        })

    (OUTPUT / "review-pack.json").write_text(json.dumps({
        "dataset_fingerprint": dataset_fingerprint(DATASET),
        "access": "evaluator_only",
        "total": len(entries),
        "selection": "Every task with a validation review flag; no sampling.",
        "note": "A flag is a question for a reviewer, not a decision. No decision is recorded here.",
        "tasks": entries,
    }, indent=2), encoding="utf-8")

    form = ["# Flagged-task review form", "",
            "Each task below produced a validation review flag. Inspect the dashboard, the question,",
            "the options, the reference answer and the evidence crops, then record one decision.", "",
            "Decisions: `approve`, `flag_ambiguity`, `flag_legibility`, `flag_evidence`, `reject`.", "",
            "| Task | Family | Flag | Decision | Reason |", "|---|---|---|---|---|"]
    for entry in entries:
        form.append(f"| `{entry['task_id']}` | {entry['family']} | {', '.join(entry['flag_reasons'])} |  |  |")
    (OUTPUT / "REVIEW_FORM.md").write_text("\n".join(form) + "\n", encoding="utf-8")

    if not (OUTPUT / "reviews.json").exists():
        write_reviews(ReviewQueue(), OUTPUT / "reviews.json")

    articles = []
    for entry in entries:
        crops = sorted((OUTPUT / "crops").glob(f"{entry['task_id']}__*.png"))
        articles.append(
            f"<article><h2>{html.escape(entry['task_id'])} - {html.escape(entry['family'])}</h2>"
            f"<p class='flag'>Flag: {html.escape(', '.join(entry['flag_reasons']))}</p>"
            f"<p>{html.escape(entry['split'])} / {html.escape(entry['layout'])} / {html.escape(entry['resolution'])} / {html.escape(entry['difficulty'])}</p>"
            f"<img class='dashboard' src='images/{entry['task_id']}.png' alt='Dashboard for {html.escape(entry['task_id'])}'/>"
            f"<p>{html.escape(entry['question'])}</p>"
            f"<ol>{''.join('<li>' + html.escape(o) + '</li>' for o in entry['options'])}</ol>"
            f"<p>Evaluator reference: <strong>{html.escape(entry['answer'])}</strong>. State: pending.</p>"
            + "".join(f"<figure><img src='crops/{c.name}' alt='{html.escape(c.stem)}'/><figcaption>{html.escape(c.stem)}</figcaption></figure>" for c in crops)
            + "</article>"
        )
    (OUTPUT / "index.html").write_text(
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>Flagged-task review</title>"
        "<style>body{font:16px Arial;max-width:1200px;margin:40px auto;padding:20px}"
        "article{border-top:1px solid #aaa;margin-top:48px;padding-top:24px}.dashboard{width:100%}"
        ".flag{color:#8a5a00;font-weight:600}figure{display:inline-block;max-width:100%;margin:8px}"
        "figure img{max-width:100%}</style>"
        f"<h1>Flagged-task review</h1><p>{len(entries)} tasks pending. No decisions recorded. Evaluator-only.</p>"
        + "".join(articles) + "</html>", encoding="utf-8")

    print(f"flagged review pack: {len(entries)} tasks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
