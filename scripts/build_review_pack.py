"""Build a stratified human-review pack.

The brief asks for at least 30 reviewed tasks, five per family, across layouts, resolutions
and difficulties. This script does not *review* anything — it produces the pack a human
reviews: a contact sheet per family, a review form, and a machine-readable manifest.

It deliberately does not pre-fill any decision. An automated inspection is not a human
review, and recording one as the other would be a fabricated result.
"""

from __future__ import annotations

import json
import html
import shutil
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from opsight.dataset import load_dataset, load_scenarios
from opsight.generator.quotas import assign_split, calibrate_difficulty
from opsight.schemas import Family
from opsight.validation.review import ReviewDecision, ReviewQueue, ReviewRecord, write_reviews
from opsight.evaluation.manifest import dataset_fingerprint
from opsight.validation.task_quality import validate_package

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "full"
OUTPUT = ROOT / "reports" / "review-pack"
PER_FAMILY = 5

# A contact sheet is a grid of thumbnails with the question beneath each one.
THUMB_W, THUMB_H = 480, 270
COLS = 2
PAD = 16
LABEL_H = 96


def _font(size: int):
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap(text: str, font, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if font.getlength(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:4]


def build_contact_sheet(entries: list[dict], title: str, path: Path) -> None:
    rows = (len(entries) + COLS - 1) // COLS
    width = COLS * THUMB_W + (COLS + 1) * PAD
    height = 60 + rows * (THUMB_H + LABEL_H + PAD) + PAD
    sheet = Image.new("RGB", (width, height), (247, 246, 243))
    draw = ImageDraw.Draw(sheet)
    title_font = _font(22)
    body_font = _font(13)
    meta_font = _font(11)

    draw.text((PAD, PAD), title, fill=(25, 25, 23), font=title_font)

    for index, entry in enumerate(entries):
        col = index % COLS
        row = index // COLS
        x = PAD + col * (THUMB_W + PAD)
        y = 60 + row * (THUMB_H + LABEL_H + PAD)

        with Image.open(entry["image"]) as opened:
            thumb = opened.convert("RGB")
            thumb.thumbnail((THUMB_W, THUMB_H))
            sheet.paste(thumb, (x, y))

        draw.rectangle((x, y, x + THUMB_W, y + THUMB_H), outline=(200, 195, 185))

        text_y = y + THUMB_H + 6
        draw.text(
            (x, text_y),
            f"{entry['task_id']}  \u00b7  {entry['difficulty']}  \u00b7  {entry['layout']}  \u00b7  {entry['resolution']}",
            fill=(109, 109, 100),
            font=meta_font,
        )
        for line in _wrap(entry["question"], body_font, THUMB_W):
            text_y += 16
            draw.text((x, text_y), line, fill=(25, 25, 23), font=body_font)
        text_y += 18
        draw.text(
            (x, text_y),
            f"answer: {entry['answer']}",
            fill=(26, 127, 55),
            font=meta_font,
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)


def main() -> int:
    packages = load_dataset(DATASET / "tasks")
    scenarios = load_scenarios(DATASET / "scenarios")
    OUTPUT.mkdir(parents=True, exist_ok=True)

    # Stratify: per family, prefer a spread of layouts, resolutions and difficulties.
    by_family: dict[Family, list] = defaultdict(list)
    for package in packages:
        by_family[package.task.family].append(package)

    selected: list[dict] = []
    fingerprint = dataset_fingerprint(DATASET)
    for family in Family:
        candidates = by_family[family]
        chosen: list = []
        seen_layouts: set[str] = set()
        seen_difficulties: set[str] = set()
        heldout = next((p for p in candidates if assign_split(scenarios[p.task.scenario_id]).value == "test"), None)
        if heldout:
            chosen.append(heldout)
            seen_layouts.add(heldout.task.layout.value)
        # First pass: one per unseen layout, then one per unseen difficulty.
        for package in candidates:
            if len(chosen) >= PER_FAMILY:
                break
            layout = package.task.layout.value
            if layout not in seen_layouts:
                seen_layouts.add(layout)
                chosen.append(package)
        for package in candidates:
            if len(chosen) >= PER_FAMILY:
                break
            if package in chosen:
                continue
            difficulty = package.task.difficulty.value
            if difficulty not in seen_difficulties:
                seen_difficulties.add(difficulty)
                chosen.append(package)
        for package in candidates:
            if len(chosen) >= PER_FAMILY:
                break
            if package not in chosen:
                chosen.append(package)

        for package in chosen:
            scenario = scenarios[package.task.scenario_id]
            score = calibrate_difficulty(package, scenario)
            image_dir = OUTPUT / "images"
            image_dir.mkdir(exist_ok=True)
            image = image_dir / f"{package.task.task_id}.png"
            shutil.copyfile(package.task.image_path, image)
            verdict = validate_package(package, scenario, crop_dir=OUTPUT / "crops")
            selected.append(
                {
                    "task_id": package.task.task_id,
                    "scenario_id": package.task.scenario_id,
                    "family": family.value,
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
                    "evidence": [r.element_id for r in package.evidence.evidence_regions],
                    "image": str(image),
                    "review_state": "pending",
                    "legibility_checks": verdict.raster,
                    "validation_issues": [i.code for i in verdict.issues],
                    "evidence_regions": [r.model_dump(mode="json") for r in package.evidence.evidence_regions],
                }
            )

    # One contact sheet per family.
    for family in Family:
        entries = [e for e in selected if e["family"] == family.value]
        if entries:
            build_contact_sheet(
                entries,
                f"{family.value.replace('_', ' ').title()} \u2014 {len(entries)} tasks for review",
                OUTPUT / f"contact-{family.value}.png",
            )

    (OUTPUT / "review-pack.json").write_text(
        json.dumps(
            {
                "per_family": PER_FAMILY,
                "dataset_fingerprint": fingerprint,
                "access": "evaluator_only",
                "total": len(selected),
                "note": (
                    "This is a review pack, not a review. No decision has been recorded. "
                    "A reviewer must inspect each task and record a decision."
                ),
                "tasks": selected,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # A blank review form, so a reviewer has a place to record decisions.
    form_lines = [
        "# Human Review Form",
        "",
        "For each task below, inspect the dashboard image, the question, the four options,",
        "the reference answer and the evidence regions. Record one decision.",
        "",
        "Decisions: `approve`, `flag_ambiguity`, `flag_legibility`, `flag_evidence`, `reject`.",
        "A non-approval requires a reason.",
        "",
        "A reviewer **cannot** change a reference answer. A wrong answer is fixed by",
        "correcting the scenario or the oracle, which keeps the task reproducible from its seed.",
        "",
        "| Task | Family | Difficulty | Decision | Reason |",
        "|---|---|---|---|---|",
    ]
    for entry in selected:
        form_lines.append(
            f"| `{entry['task_id']}` | {entry['family']} | {entry['difficulty']} |  |  |"
        )
    (OUTPUT / "REVIEW_FORM.md").write_text("\n".join(form_lines) + "\n", encoding="utf-8")

    # An empty review queue, so the site reports 0 reviewed rather than a fabricated number.
    if not (OUTPUT / "reviews.json").exists():
        write_reviews(ReviewQueue(), OUTPUT / "reviews.json")

    articles = []
    for entry in selected:
        crops = sorted((OUTPUT / "crops").glob(f"{entry['task_id']}__*.png"))
        articles.append(f"<article><h2>{html.escape(entry['task_id'])} - {html.escape(entry['family'])}</h2>"
                        f"<p>{html.escape(entry['split'])} / {html.escape(entry['layout'])} / {html.escape(entry['resolution'])} / {html.escape(entry['difficulty'])}</p>"
                        f"<img class='dashboard' src='images/{entry['task_id']}.png' alt='Dashboard'/><p>{html.escape(entry['question'])}</p>"
                        f"<ol>{''.join('<li>'+html.escape(option)+'</li>' for option in entry['options'])}</ol>"
                        f"<p>Evaluator reference: <strong>{html.escape(entry['answer'])}</strong>. State: pending.</p>"
                        + ''.join(f"<figure><img src='crops/{c.name}' alt='{html.escape(c.stem)}'/><figcaption>{html.escape(c.stem)}</figcaption></figure>" for c in crops)
                        + "<p>Assess legibility, ambiguity and evidence support; record a decision with the review command.</p></article>")
    (OUTPUT / "index.html").write_text("<!doctype html><html lang='en'><meta charset='utf-8'><title>Evaluator-only human review</title>"
                                     "<style>body{font:16px Arial;max-width:1200px;margin:40px auto;padding:20px}article{border-top:1px solid #aaa;margin-top:48px;padding-top:24px}.dashboard{width:100%}figure{display:inline-block;max-width:100%;margin:8px}figure img{max-width:100%}</style>"
                                     "<h1>Evaluator-only review pack</h1><p>30 tasks pending. No approvals have been recorded. Do not publish this pack.</p>"
                                     + ''.join(articles) + "</html>", encoding="utf-8")

    print(f"review pack: {len(selected)} tasks, {PER_FAMILY} per family")
    for family in Family:
        count = sum(1 for e in selected if e["family"] == family.value)
        print(f"  {family.value:22s} {count}")
    print(f"written to {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
