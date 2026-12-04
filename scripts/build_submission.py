"""Package measured, public-safe submission artifacts and bounded form text."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from build_deck import load_release

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://opsight-benchmark.vercel.app"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    release = load_release()
    report, research, benchmark = (release[key] for key in ("report", "research", "benchmark"))
    validation = research["validation"]
    build_receipt = json.loads((ROOT / "reports" / "release" / "deck-build.json").read_text(encoding="utf-8"))
    deck = ROOT / "OpsSight_Submission.pptx"
    if build_receipt["deck_sha256"] != digest(deck) or build_receipt["sources"] != release["sources"]:
        raise ValueError("Deck or source artifacts changed; rebuild the deck before packaging")
    movie = ROOT / "OpsSight_Demo.mp4"
    if digest(movie) != release["demo"]["sha256"]:
        raise ValueError("Demo recording no longer matches its verified receipt")
    pdf_dir = ROOT / "reports" / "deck-pdf"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    soffice = shutil.which("soffice") or str(Path("C:\\Program Files\\LibreOffice\\program\\soffice.exe"))
    subprocess.run([soffice, f"-env:UserInstallation={(pdf_dir / 'lo-profile').as_uri()}", "--headless", "--convert-to", "pdf",
                    "--outdir", str(pdf_dir), str(deck)], check=True, timeout=120, capture_output=True, text=True)
    rendered_pdf = pdf_dir / "OpsSight_Submission.pdf"
    if not rendered_pdf.is_file() or rendered_pdf.stat().st_size < 1000:
        raise ValueError("LibreOffice did not produce a valid PDF")
    pdf = ROOT / "OpsSight_Innodata_Final_Submission.pdf"
    shutil.copyfile(rendered_pdf, pdf)
    public = ROOT / "web" / "public" / "submission"
    public.mkdir(parents=True, exist_ok=True)
    artifacts = {}
    for path in (deck, pdf, movie):
        target = public / path.name
        shutil.copyfile(path, target)
        artifacts[path.name] = {"bytes": path.stat().st_size, "sha256": digest(path),
                                "url": f"{BASE}/submission/{path.name}"}
    first, second = (model["metrics"] for model in report["models"])
    cf = research["counterfactuals"]["statistics"]
    brief = (
        "OpsSight generates synthetic industrial dashboards, derives visual questions and computes reference answers "
        "with a deterministic oracle. A second derivation reads painted DOM text and chart geometry; PNG heuristics "
        "flag evidence risks. Studio runs generation, validation and export in the browser. "
        f"The release has {benchmark['task_count']} archived tasks in {benchmark['scenario_count']} scenarios: "
        f"{validation['valid']} valid, {validation['invalid']} rejected, {validation['review_required']} flagged for review. "
        f"Counterfactuals passed {cf['answer_changing_succeeded']}/{cf['answer_changing_requested']} changing and "
        f"{cf['answer_invariant_succeeded']}/{cf['answer_invariant_requested']} invariant cases. "
        f"Mirage decision form scored {first['correct']}/{first['scorable']}; OCR {second['correct']}/{second['scorable']}, "
        f"from {first['total_tasks']} attempts each. These are separate modes, neither question-conditioned. "
        "Frontier inference and human review remain pending. Test references were historically disclosed; current "
        "public exports withhold them."
    )
    technology = (
        "Python 3.12, Pydantic, Playwright Chromium, HTML/CSS/SVG, Pillow, NumPy, pandas, Matplotlib, Typer and httpx. "
        "cactus-compute 4.3.1 provides the optional local Mirage baseline. Next.js 16, React 19, TypeScript 5.7 and "
        "Recharts 3 provide the Vercel-compatible static application with Light, Dark and System themes. "
        "The browser Studio uses a TypeScript generator, deterministic oracle and DOM validator. "
        f"Materialized oracle/validation parity passes on {release['parity']['tasks']} Python tasks; seeded generators "
        "and renderer geometry differ. Private Python scoring records a submission before loading references. "
        "The core pipeline and tests need no paid API key. Real question-conditioned inference requires provider "
        "credentials and an explicit model ID."
    )
    for label, value in (("Prototype Brief", brief), ("Technology Stack", technology)):
        if len(value) > 1024:
            raise ValueError(f"{label}: {len(value)} characters exceeds 1,024")
    form = f"""# Submission Form Content

Prepared from `{benchmark['benchmark_version']}` / `{report['run_id']}`. **Not submitted.**

## Team

The Silicon OGs. Team leader: Parthajit Das.

## Challenge

```text
Visual Task Factory
```

## Prototype Brief

{len(brief)} characters, including spaces; limit 1,024.

```text
{brief}
```

## Technology Stack

{len(technology)} characters, including spaces; limit 1,024.

```text
{technology}
```

## Repository

https://github.com/UniquePratham/opsight

Private as requested. A public-repository requirement needs the owner's access decision;
do not label this link public or claim anonymous access.

## Application

{BASE}/studio/

## Demo Video

{artifacts[movie.name]['url']}

Real production-app walkthrough: {release['demo']['duration_seconds']:.2f} seconds, 1366 x 768,
16 captioned scenes, no narration. Browser interactions and JSON export were verified.
Direct MP4 URL; deployment verification is recorded in the release handover.

## Solution Deck

- [Editable PowerPoint](../OpsSight_Submission.pptx): {artifacts[deck.name]['url']}
- [PDF](../OpsSight_Innodata_Final_Submission.pdf): {artifacts[pdf.name]['url']}
- 13 slides, official template, speaker notes and fade transitions.

## Remaining actions

| Action | Status |
|---|---|
| Genuine frontier inference on test inputs | Blocked: credentials and model IDs absent |
| Human decisions on 30-task review pack | Pending; zero decisions recorded |
| Repository access for judges | Owner decision; remains private |
| Narration, if required by the portal | Recording is captioned and silent |
| Upload artifacts and submit form | Requires submission-portal login |

No frontier result, human approval or portal submission is represented as completed.
"""
    (ROOT / "docs" / "SUBMISSION_FORM.md").write_text(form, encoding="utf-8")
    receipt = {"benchmark": benchmark["benchmark_version"], "run": report["run_id"],
               "artifacts": artifacts, "form_characters": {"prototype": len(brief), "technology": len(technology)},
               "demo_seconds": release["demo"]["duration_seconds"], "portal_submitted": False,
               "deployment_verified": False}
    (ROOT / "reports" / "release" / "submission.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"Packaged {len(artifacts)} artifacts; form lengths {len(brief)}/{len(technology)}; deployment verification pending")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
