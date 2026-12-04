# OpsSight

**Build the benchmark that tests whether AI can actually see what operators see.**

**[Live dataset browser](https://opsight-benchmark.vercel.app)** &middot;
**[Submission deck](OpsSight_Submission.pptx)** &middot;
**[Architecture](docs/ARCHITECTURE.md)** &middot;
**[Validation method](docs/VALIDATION.md)**

Current release: **309 generated tasks, 304 accepted after audit, 5 rejected**. Model metrics
are computed over the 304 accepted tasks only. A real question-conditioned vision model was
run on a freshly generated, never-published held-out set: **12/69 correct (17.4%)**, below the
25% random-choice reference. See [Technical report](docs/TECHNICAL_REPORT.md) for populations,
disclosure and limitations.

OpsSight is a reproducible **Visual Task Factory** for industrial operational dashboards. It
generates synthetic monitoring interfaces, derives visual-reasoning questions from the same
structured scenario that produced them, computes reference answers with deterministic Python,
and validates that every answer is actually visible in the rendered screenshot.

The core idea is a strict separation of five stages:

```
scenario generation  ->  rendering  ->  question generation  ->  reference calculation  ->  validation
```

No stage may invent a value the previous stage did not produce, and the evaluated model only
ever receives the screenshot and the question.

---

## Why this matters

An operator reads a dashboard to decide whether a machine is safe. A multimodal model that
can describe an image is not necessarily able to:

- read a temperature correctly,
- associate an alarm with the right machine,
- interpret a chart's trend,
- distinguish a warning from a critical state,
- join information across panels.

OpsSight measures those specific capabilities with tasks whose answers are known
independently of any model.

---

## Quick start

```bash
# 1. Install
python -m pip install -e .
python -m playwright install chromium

# 2. Generate a dataset (scenarios + screenshots + tasks + validation)
opssight generate --count 40 --seed 42 --output datasets/demo

# 3. Inspect one task
opssight preview --task OPS-0001-T01 --dataset datasets/demo

# 4. Re-validate the whole dataset
opssight validate --dataset datasets/demo

# 5. Evaluate the local Mirage baseline
pip install -U cactus-compute
opssight evaluate --dataset datasets/demo --models mirage,mirage-ocr --output runs/latest

# 6. Build the report
opssight report --run runs/latest --dataset datasets/demo --output reports/latest
```

Or run the whole pipeline in one command:

```bash
opssight demo --count 12 --seed 42 --models mirage
```

---

## What gets generated

Each scenario produces a self-contained task package:

```
datasets/demo/
  scenarios/OPS-0001/
    scenario.json        # authoritative ground truth (never shown to a model)
    image.png            # the rendered dashboard
    dashboard.html       # the exact HTML that was screenshotted
  tasks/OPS-0001-T01/
    task.json            # public: question + options only
    ground_truth.json    # hidden: answer + calculation trace
    evidence.json        # hidden: evidence regions and bounding boxes
    manifest.json        # hidden: seed, versions, image hash
    render_manifest.json # hidden: every painted element and its geometry
  generation_report.json
```

`task.json` contains no answer field. `ground_truth.json` is never passed to an adapter.

---

## Six reasoning families

| Family | What it tests | Example |
|---|---|---|
| `ocr_identification` | Read labels and exact values | "Which equipment shows the highest pressure reading?" |
| `threshold_reasoning` | Compare readings against displayed limits | "Which equipment is above its warning threshold but below critical?" |
| `chart_trend` | Interpret plotted geometry | "Which series shows the largest increase from first to last point?" |
| `cross_panel` | Join information across panels | "The critical alarm names one machine. What is its temperature?" |
| `spatial_layout` | Read the process schematic | "Which equipment appears between H-454 and M-222?" |
| `anomaly_detection` | Find a deliberate inconsistency | "Which equipment's status label contradicts its readings?" |

---

## Six layouts, four themes, three resolutions

Layouts are materially different information architectures, not re-skins:

`grid` · `sidebar` · `multi_column` · `equipment_centric` · `alarm_focused` · `chart_heavy`

Themes: `dark` · `light` · `high_contrast` · `compact`
Resolutions: `1280x720` · `1440x900` · `1600x900`

Every layout paints the panels the validator depends on (thresholds, equipment readings,
schematic). A layout that omits one raises `LayoutInvariantError` at render time rather than
silently producing unverifiable tasks.

---

## Validation: how "the answer is visible" is measured

A task is valid only when all of these hold:

1. **Option integrity** — four unique options, exactly one correct.
2. **No answer leakage** — the question text does not contain the answer.
3. **Evidence exists** — every declared region was rendered, is visible, and lies inside the image.
4. **Independent re-derivation** — the answer is recomputed from the *rendered DOM* and must match.
5. **Image integrity** — the screenshot exists and its SHA-256 matches the manifest.
6. **Raster evidence heuristics** — actual PNG crops are checked for content, contrast and
   clipping risks. Flags require review; an unreadable image is an error.

Check 4 is the important one. `view_from_manifest()` rebuilds a scenario view using only what
was painted: text read from the DOM, chart values recovered by inverting the published SVG
y-axis mapping, and schematic order derived from painted geometry. The same oracle then runs
over both views. If they disagree, the question depends on something the screenshot does not
show, and the task is rejected.

### Mutation testing

Seven deliberate breaks are applied to a task copy, and the validator must catch each one:

| Mutation | Detected by |
|---|---|
| `answer_swapped` | DOM re-derivation |
| `option_duplicated` | option integrity |
| `answer_leaked` | leakage check |
| `evidence_dropped` | evidence check |
| `evidence_degenerate` | bounding-box check |
| `image_hash_corrupted` | hash check |
| `rendered_value_corrupted` | DOM re-derivation (template-aware) |

Current release audit: **7/7 standard and 8/8 targeted manifest mutations detected**.

### Counterfactual sensitivity

Each sampled task is re-rendered with the evidence its own question depends on deliberately
altered — the metric leader swapped, the schematic reversed, the maintenance note moved. The
reference answer must change. A pair whose answer does not change means the question was
answerable without the image.

---

## Model adapters

| Adapter | Provider | Question-conditioned | Notes |
|---|---|---|---|
| `mirage` | Cactus Compute (local) | **No** | Decision form: `extract()` with an enum of the four options |
| `mirage-ocr` | Cactus Compute (local) | **No** | Separate perception-only experiment: OCR text matched against options |
| `openai` | Any OpenAI-compatible endpoint | Yes | OpenAI, Azure-compatible gateways, OpenRouter, vLLM, Ollama |
| `gemini` | Google Generative Language API | Yes | REST, no extra SDK |
| `mock` | none | n/a | Deterministic, for tests and offline demos |

### An honest note on Mirage

Mirage's documented interface is `describe(image)` and `extract(image, form)`. Neither accepts
a question. The decision form scores the four options against the image, so it measures
**option discrimination**, not question-conditioned reasoning. The adapter records
`question_conditioned: false` in every prediction and the report states the limitation.

The OCR mode is a separate experiment and is reported separately. It can only succeed when
exactly one option appears in the image; on a dashboard that shows every machine identifier,
several options are always present, so abstention is the honest outcome.

---

## Evaluation status taxonomy

An infrastructure failure is never counted as a wrong answer:

`correct` · `incorrect` · `abstained` · `unparseable` · `timeout` · `unsupported` · `provider_error` · `skipped`

Accuracy is computed over `correct + incorrect` only. Every metric reports its sample size and
a Wilson score interval.

---

## Configuration

Copy `.env.example` to `.env` and fill in only what you need:

```bash
CACTUS_TELEMETRY=0          # disable anonymous Cactus telemetry
OPENAI_API_KEY=             # optional
OPENAI_MODEL=               # optional
OPENAI_BASE_URL=            # optional, for non-OpenAI gateways
GEMINI_API_KEY=             # optional
GEMINI_MODEL=               # optional
```

Model registry: [`configs/models.yaml`](configs/models.yaml)
Generation defaults: [`configs/default.yaml`](configs/default.yaml)

---

## Docker

```bash
docker build -t opsight .
docker run --rm -v "$PWD/datasets:/app/datasets" opsight generate --count 20 --seed 42
```

The default image runs generation, validation and reporting without any API key. Mirage is an
optional extra (`pip install -e ".[mirage]"`) and is never downloaded during the build.

---

## Tests

```bash
pytest -q                    # full suite
pytest -q -m "not slow"      # skip browser-dependent tests
```

The suite covers the generator, renderer, question factory, oracle, evidence validation,
adapters (with mocked HTTP), evaluation metrics, regression round-trips and mutation testing.
No test requires a paid API or a model download.

---

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — module map and data flow
- [docs/METHODOLOGY.md](docs/METHODOLOGY.md) — generation, rendering and question design
- [docs/VALIDATION.md](docs/VALIDATION.md) — the validation and mutation methodology
- [docs/MODEL_LIMITATIONS.md](docs/MODEL_LIMITATIONS.md) — what the results do and do not show

## Submission deck

**[OpsSight_Submission.pptx](OpsSight_Submission.pptx)** — 13 slides built from the Innodata
hackathon template, with speaker notes on every slide and entrance animations that play on
slide entry.

Rebuild it after changing any figure:

```bash
python scripts/build_deck.py
```

The script extracts the template's branding images itself, so it needs no manual step. It
reads the real screenshots from `datasets/demo/scenarios/` and the real chart from
`reports/latest/charts/`, so the deck cannot drift from the measured results.

### No "Click to add" boxes

The template's master carries empty title and body placeholders, and a layout inherits them
unless told otherwise — which is what draws the "Click to add title" box behind every slide.
The build handles this in two places:

- every slide uses the `BLANK` layout, and any placeholder on the slide is removed;
- that layout is marked `showMasterSp="0"`, so the master's placeholders are not inherited.

Verified: 0 placeholders on all 13 slides, and `showMasterSp="0"` on the layout they use.

## Research-grade evaluation

The pipeline has been extended from a working prototype into a reproducible evaluation
framework. Each addition is backed by tests and by an artefact you can inspect.

### Model capability contract

`src/opsight/adapters/capabilities.py` declares what each adapter can actually do, with the
evidence for every claim in `verified_against`. A validator rejects incoherent declarations,
so a model cannot be declared question-conditioned without accepting an image and options.

Mirage was probed directly against `cactus-compute` 4.3.1: `describe(..., question=<q>)`
returns output **byte-identical** to the call without the question, and the same holds for
`prompt=<q>` and `extract(..., question=<q>)`. It is therefore declared
`CONSTRAINED_DECISION` / `OPTION_DISCRIMINATION`, not question-conditioned. OCR is a separate
`OCR_ONLY` / `OCR` experiment. Neither is comparable with a reasoning run.

### Prediction states and coverage

Eight exclusive statuses: `correct`, `incorrect`, `abstained`, `unparseable`, `timeout`,
`unsupported`, `provider_error`, `skipped`. An abstention is a decision, not a parse failure, and an API
timeout is not a reasoning failure.

Every prediction carries `input_mode`. Metrics include `coverage` (scorable ÷ requested) and
`exact_match_rate` (correct ÷ requested), which is what stops a model that answers 6 of 120
from looking competitive on accuracy alone.

### Raster evidence validation

The DOM check reads facts from the page. `validation/raster.py` crops actual PNG regions
and checks size, content, contrast and edge clipping. These are heuristics, not semantic
OCR or proof of human legibility. Risks flag review; an unreadable image is an error.

### Human review

`validation/review.py` records approve / flag / reject decisions. A reviewer **cannot** change
a reference answer — the record has no field for one — so a wrong answer is fixed by
correcting the scenario or the oracle, which keeps the task reproducible from its seed. A
non-approval requires a reason, and the review sample is seeded so the audit is reproducible.

### Counterfactuals in both directions

`validation/counterfactual_engine.py` tests answer-changing mutations (change the evidence the
answer reads; the answer must move) and answer-invariant mutations (change evidence it does
not read; the answer must stay). A mutation that invalidates the template is recorded as
`invalid` and never counted as a success.

Measured on the release, three tasks per family per direction: **18/18 answer-changing,
18/18 answer-invariant, 0 invalid, 0 failed**, with fixed questions and rerendered evidence.

### Dataset: 300+ tasks with quotas, calibration and splits

`generator/quotas.py` and `generator/quota_pipeline.py` keep generating until every family
reaches its quota. Measured result: **309 tasks, 50+ in each of the six families**, across 136
scenarios, all six layouts and all three resolutions.

Difficulty is computed from measurable properties (panels spanned, reasoning steps, runner-up
margin, entity count, density) rather than declared by the template, and the components are
stored so the score can be argued with.

Splits are assigned **by scenario**, so two questions about one dashboard cannot straddle a
boundary and leak the image into the test set. Layouts are shared across splits.
Result: 202 development / 23 validation / 84 test. Test references were historically public;
the current protected export does not establish an undisclosed test set.

### Statistics and reproducibility

`evaluation/comparison.py` provides paired comparison on the common task subset, McNemar's
test on the discordant pairs, a bootstrap interval for the difference, and an error taxonomy.
A common subset below 10 tasks is marked **not comparable**. Incompatible input modes are
excluded from comparisons; Mirage decision-form and OCR results are separate experiments.

`evaluation/manifest.py` records git commit, dependency versions, dataset fingerprint and
per-model settings, and refuses to overwrite a different run's manifest.

### Python/TypeScript parity

`scripts/verify_parity.py` runs TypeScript on materialized Python scenarios, questions,
options and DOM manifests. All **309 answers and validation verdicts match**. The PRNGs and
renderers differ; full seeded generation, question and geometry parity is not claimed.

### Commands

```bash
# Generate 300+ tasks with family quotas
python -c "from opsight.generator.quota_pipeline import generate_to_quota; \
from opsight.generator.quotas import QuotaPlan; from pathlib import Path; \
generate_to_quota(QuotaPlan.uniform(50, max_scenarios=260), seed=42, output=Path('datasets/full'))"

# Counterfactuals in both directions
python scripts/run_counterfactuals.py

# Build the canonical release the site consumes
python scripts/build_release.py

# Tests
python -m pytest tests -q
```

### Known limitations

- **No frontier model was evaluated.** No API credentials are configured in this environment,
  so the frontier adapter reports `not_run` rather than a fabricated metric. The adapter, its
  strict response schema and its parsing are implemented and tested against a fake client.
- Mirage's decision form cannot be question-conditioned; that is a property of the model, not
  a gap in the harness, and it is reported as such.
- Raster risks flag review; missing or unreadable images are rejected.
- Human review is implemented but no reviews have been recorded yet, so the acceptance rate is
  reported as `n/a` rather than as 100%.

---

## Dataset browser

A static Next.js site that reads the generated dataset and renders it as a browsable
benchmark: every task with its evidence regions, every scenario, the full evaluation
breakdown, and the validation evidence.

```bash
cd web
npm install
npm run dev      # http://localhost:3000
npm run build    # static export to out/
```

### Studio: the pipeline, running in the browser

`/studio` is not a gallery of output — it runs the project. The generator, the oracle and
the validator are ported to TypeScript in `web/src/lib/opsight/` and execute in the tab:

| Stage | Module | What it does |
|---|---|---|
| plan | `generator.ts` | spreads N scenarios across the variation axes |
| generate | `generator.ts` | a validated structured scenario per request |
| render | `renderer.ts` | paints the dashboard into a live DOM and reads back what was painted |
| question | `templates.ts`, `factory.ts` | derives tasks, rejecting ill-posed ones |
| validate | `validation.ts` | re-derives every answer from the painted page |

The verified quick run (seed 42, four scenarios) produces **12/12 valid tasks and 7/7
detected mutations**. Runtime depends on the device. JSON and CSV exports work in the page.
Studio has five DOM-level checks; it does not perform the Python pipeline's PNG hash and
raster validation.

The port is faithful to the Python package but not bit-identical: the PRNG is
xmur3 + mulberry32 rather than CPython's Mersenne Twister, so a given seed produces a
different (but equally reproducible) dataset. Matching CPython's stream was not a goal; a
documented algorithm that is identical in every browser is a stronger guarantee than an
accidental one.

Two bugs found while porting are worth recording, because both would have made the
validation claim false:

- The renderer painted only three of five metrics, so the validator could not read the other
  two and every task failed for the wrong reason. It now paints all five.
- `viewFromManifest` copied the scenario's anomaly list instead of deriving it. An anomaly
  *is* "the equipment whose displayed status contradicts its readings", which is a property
  of the painted page — copying it made the derivation check circular for that family, and
  the mutation survived. It is now derived from the painted status labels.

The site is deployed at
**[opsight-benchmark.vercel.app](https://opsight-benchmark.vercel.app)**.

The Vercel project root is `web/`, so the Git integration builds the app directly. Pushing to
`main` deploys automatically.

`npm run prepare-data` reads `datasets/full` and `reports/release` and writes
`web/src/data/dataset.json` plus the images. The prepared data is committed, because the
Vercel project root is `web/` and the parent dataset is not uploaded; the script becomes a
no-op when the source dataset is absent.

### Design notes

The site is a dataset browser, so the data is the design. The visual language is technical
editorial rather than dashboard: one measured grid, hairline rules instead of boxes, tabular
numerals, one accent, and a sequential ramp for ordered categories.

A bordered surface is used only where information genuinely belongs together — a chart with
its caption, a table with its legend. Everything else is an open section with a numbered rule,
an inline statistic strip, or a table. That is what keeps the page from reading as a grid of
identical cards.

Typography is two faces with two jobs: Inter for prose and headings, JetBrains Mono for every
identifier, seed, resolution and number, so quantitative values align on a column.

Charts are Recharts and are drawn at their final size on the first frame
(`isAnimationActive={false}`). Recharts animates a bar by growing it from zero width, so a
viewport resize restarts the animation and a full-page screenshot captures empty plot areas
while the DOM holds correct geometry. A research figure is a measurement, not an entrance
effect.

The theme control is a three-way segmented selector (light, dark, system) rather than a
cycling button, because a cycle hides two of the three states behind repeated clicks.

Every figure carries its sample size and a Wilson interval. A group with no scorable
prediction is reported as *unavailable*, never plotted at zero.

---

## Limitations

- Dashboards are synthetic. They are plausible operational interfaces, not real plant data.
- Rendering depends on host fonts. A host without Inter falls back to Segoe UI or Arial, which
  changes glyph metrics but not the scenario, question or reference answer.
- Mirage is a 51M-parameter local model; its results are a baseline, not a frontier comparison.
- Wilson intervals are wide at small n. The report always shows `n` next to every figure.
