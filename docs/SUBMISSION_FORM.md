# Submission Form Content

Prepared for the Hack2Skill submission form. **Not yet submitted** — the fields below are
ready to paste.

---

## Challenge

```
Visual Task Factory
```

---

## Prototype Brief

Character limit: 1,024. Length below: 1,011.

```
OpsSight is a benchmark factory for visual reasoning over industrial dashboards. It generates synthetic plant dashboards from a seed, derives questions from them, and computes every reference answer deterministically — no model is involved in producing ground truth.

The core contribution is proof, not description. Each scenario has two views: the authoritative structured record, and a reduced view rebuilt only from what was rendered — DOM text, chart geometry inverted through the axis mapping published on the SVG, and schematic order from bounding boxes. The same oracle runs over both. If the answers disagree, the task is rejected, because its evidence is not visible in the image.

This is measured, not assumed. It caught a real bug: a bar chart of a history plotted the oldest reading instead of the current one, so a "highest current value" question was answered from the wrong end of the series.

Current dataset: 309 tasks across six reasoning families, 309/309 validated, 7/7 mutation tests detected, 12/12 counterfactuals (6 answer-changing, 6 answer-invariant). Random-choice floor is 25%; answer positions are balanced (chi-square 2.56, 3 df).

Mirage was probed, not assumed: passing a question to describe() returns byte-identical output, so it is classified as option discrimination, not question-conditioned reasoning. No frontier model was evaluated — no credentials were available — and the run reports not_run rather than a fabricated metric.
```

---

## Technology Stack

Character limit: 1,024. Length below: 1,006.

```
Python 3.12 — generation, oracle, validation, evaluation
  pydantic 2.14 — typed data contracts
  Playwright 1.64 — dashboard rendering and DOM manifest capture
  Pillow 13.0 — raster evidence validation
  numpy 2.5 — metrics and bootstrap resampling
  httpx 0.28 — provider adapters
  cactus-compute 4.3.1 — local Mirage baseline
  typer 0.29 + rich 15.0 — CLI

Next.js 16 + TypeScript 5.7 — static site, 310 pages
  Recharts 3.11 — charts
  next-themes — light/dark/system
  Tailwind-free semantic token CSS

The browser Studio runs a TypeScript port of the generator, oracle and validator, so the pipeline executes client-side with no server. Python and TypeScript are held to a parity contract: given the same scenario, both must produce the same questions, options, answers and validation verdicts.

Deployment: Vercel static export. Generation, validation, reference-answer calculation and the full test suite run without any paid API key.
```

---

## GitHub Public Repository Link

```
https://github.com/UniquePratham/opsight
```

**Status: currently private.** Must be made public before submission. This is a manual
action — see the remaining-actions list.

---

## Demo Video Link

```
NOT YET RECORDED
```

A 3–4 minute walkthrough is specified in the release brief. It requires a screen recording,
which cannot be produced from this environment. See the remaining-actions list.

---

## Solution Deck

```
OpsSight_Submission.pptx  (13 slides, 0 placeholders, 13 speaker notes)
```

Export to PDF as `OpsSight_Innodata_Final_Submission.pdf` before upload.

---

## Remaining manual actions

| # | Action | Why it cannot be automated here |
|---|---|---|
| 1 | Make the GitHub repository public | Requires the account owner's consent |
| 2 | Record the 3–4 minute demo video | Requires a screen recorder and narration |
| 3 | Upload the video and paste its URL | Requires a hosting account |
| 4 | Export the deck to PDF and upload | Requires the submission portal |
| 5 | Submit the form | Requires the portal and the team's login |
| 6 | Run a frontier model evaluation | Requires an API key |

None of these have been claimed as done.
