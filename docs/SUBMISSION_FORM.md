# Submission Form Content

Prepared from `opsight-final-001` / `run-20261203-161650-rescored-v2`. **Not submitted.**

## Team

The Silicon OGs. Team leader: Parthajit Das.

## Challenge

```text
Visual Task Factory
```

## Prototype Brief

721 characters, including spaces; limit 1,024.

```text
OpsSight generates synthetic industrial dashboards, derives visual questions and computes reference answers with a deterministic oracle. A second derivation reads painted DOM text and chart geometry; PNG heuristics flag evidence risks. Studio runs generation, validation and export in the browser. The release has 309 archived tasks in 136 scenarios: 304 valid, 5 rejected, 38 flagged for review. Counterfactuals passed 18/18 changing and 18/18 invariant cases. Mirage decision form scored 29/88; OCR 9/25, from 309 attempts each. These are separate modes, neither question-conditioned. Frontier inference and human review remain pending. Test references were historically disclosed; current public exports withhold them.
```

## Technology Stack

727 characters, including spaces; limit 1,024.

```text
Python 3.12, Pydantic, Playwright Chromium, HTML/CSS/SVG, Pillow, NumPy, pandas, Matplotlib, Typer and httpx. cactus-compute 4.3.1 provides the optional local Mirage baseline. Next.js 16, React 19, TypeScript 5.7 and Recharts 3 provide the Vercel-compatible static application with Light, Dark and System themes. The browser Studio uses a TypeScript generator, deterministic oracle and DOM validator. Materialized oracle/validation parity passes on 309 Python tasks; seeded generators and renderer geometry differ. Private Python scoring records a submission before loading references. The core pipeline and tests need no paid API key. Real question-conditioned inference requires provider credentials and an explicit model ID.
```

## Repository

https://github.com/UniquePratham/opsight

Private as requested. A public-repository requirement needs the owner's access decision;
do not label this link public or claim anonymous access.

## Application

https://opsight-benchmark.vercel.app/studio/

## Demo Video

https://opsight-benchmark.vercel.app/submission/OpsSight_Demo.mp4

Real production-app walkthrough: 209.96 seconds, 1366 x 768,
16 captioned scenes, no narration. Browser interactions and JSON export were verified.
Direct MP4 URL; deployment verification is recorded in the release handover.

## Solution Deck

- [Editable PowerPoint](../OpsSight_Submission.pptx): https://opsight-benchmark.vercel.app/submission/OpsSight_Submission.pptx
- [PDF](../OpsSight_Innodata_Final_Submission.pdf): https://opsight-benchmark.vercel.app/submission/OpsSight_Innodata_Final_Submission.pdf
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
