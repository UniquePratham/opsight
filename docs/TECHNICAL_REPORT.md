# OpsSight — Technical Report

**Team:** The Silicon OGs · **Track:** Innodata AI Hackathon, Visual Task Factory
**Live:** https://opsight-benchmark.vercel.app · **Repository:** https://github.com/UniquePratham/opsight

---

## 1. Executive summary

OpsSight is a benchmark factory for visual reasoning over industrial operational dashboards.
It generates synthetic plant dashboards, derives questions from them, computes every
reference answer deterministically, and checks whether it can be recovered from the
rendered page. DOM derivation, geometry checks and PNG heuristics provide complementary
evidence; they do not establish human text legibility.

The contribution is controlled generation with a deterministic oracle and a second
derivation from painted evidence. Historical tasks that fail a later audit remain visible
with their rejection status; their archived images and predictions are not rewritten.

Release: `opsight-final-001`, fingerprint `67ba0cafbc2d637d34afc03248022a0b`,
active run `run-20261203-161650-rescored-v2`. All active summaries derive from the same
rescored raw predictions. The original 120-task experiment is labelled historical.

Measured on the current dataset:

| Figure | Value |
|---|---|
| Tasks | 309 |
| Scenarios | 136 |
| Families | 6, each with 50+ tasks |
| Current validation | 304 valid / 309; 5 rejected for covered evidence |
| Requires review | 38 tasks; may overlap other statuses |
| Mutation tests | 7 / 7 standard and 8 / 8 targeted detected |
| Counterfactuals | 36 / 36 (18 changing, 18 invariant) |
| Test split | 84 tasks, 12+ per family; historically disclosed |
| Random-choice floor | 25.0% |
| Answer-position balance | χ² = 2.573, 3 df; A68, B74, C87, D80 |
| Human decisions | 0; 30-task review pack prepared |

---

## 2. The industrial monitoring application

A plant operator reads a dashboard to answer questions like *which machine is in the
maintenance queue and also has the highest vibration?* Getting that wrong is not a
cosmetic error. A missed critical alarm, a misread threshold, or a wrong association between
an alarm and a machine are the failure modes that precede downtime or a safety event.

Multimodal models are increasingly proposed for this kind of monitoring. The question this
project asks is narrow and answerable: **can a model actually read the dashboard, or can it
only describe it?**

---

## 3. Why visual errors matter

Three error classes are specific to dashboards and invisible to image-description benchmarks:

1. **Numeric misreading.** A model that says "the temperature is elevated" has not read
   `84.3 °C`. Threshold reasoning requires the number.
2. **Association errors.** The alarm panel names one machine; the equipment panel shows its
   readings. Joining the two panels is a distinct operation from reading either.
3. **Spatial and trend errors.** Which node is third in the schematic, which series is
   falling, which value is highest at the rightmost point — these require reading geometry,
   not text.

A benchmark that only asks "what is in this image?" cannot distinguish a model that reads
from one that guesses plausibly.

---

## 4. Limitations of existing benchmarks

Manually curated visual question-answering datasets have three problems for this use case:

- **They are not reproducible.** A fixed image set cannot be regenerated, so a result cannot
  be re-derived from a seed.
- **Their answers are not independently verifiable.** A human wrote the answer; there is no
  second, mechanical derivation to check it against.
- **They do not vary the reasoning operation.** Ten questions about the same image often
  test one capability ten times.

OpsSight addresses all three: generation is seeded, answers are computed twice from two
independent sources, and the six families test different operations.

---

## 5. Why synthetic dashboards

Real plant dashboards can carry restricted operational data. Synthetic generation
provides controlled variation without publishing plant records:

- **Ground truth is known by construction.** The generator knows which machine is critical,
  so the oracle can compute the answer rather than being told it.
- **The variation axes are controlled.** Six layouts, four themes, three resolutions and
  three complexity levels can be sampled deliberately rather than hoped for.
- **A counterfactual is possible.** The same scenario can be re-rendered with one value
  changed, which is what makes answer-sensitivity testable.

The trade-off is stated plainly: synthetic dashboards are plausible operational interfaces,
not real plant data. Benchmark performance on them is not evidence of industrial safety.

---

## 6. Synthetic generation methodology

Generation is a pure function of `(seed, scenario_id, config)`. Every random decision flows
through a named seed stream, so adding a new consumer later cannot shift the numbers an
existing consumer sees.

```
seed ──► SeedStream("scenario:OPS-0001")
           ├─ fork("thresholds")   facility-wide warning/critical limits
           ├─ fork("identities")   equipment ids and types
           ├─ fork("readings:<id>") per-machine sensor values
           ├─ fork("alarms")       alarms derived from readings
           ├─ fork("maintenance")  maintenance queue
           └─ fork("history:<id>") charted series
```

Thresholds are generated **before** readings, so readings can be placed deliberately into
normal, warning and critical bands. That ordering is what makes threshold questions
well-posed: the generator knows which machine is in which band, and the oracle re-derives it
from the displayed numbers.

Readings are rounded to display precision **before** status is derived, so the number on
screen and the number in the answer agree exactly.

---

## 7. The six reasoning families

| Family | Operation | Example |
|---|---|---|
| OCR and identification | read a value or identifier | *What is the exact displayed vibration for M-122?* |
| Threshold reasoning | compare a reading to a displayed limit | *Which equipment is at or above the critical pressure threshold?* |
| Chart and trend | read plotted geometry | *Which series shows the largest increase from first to last point?* |
| Cross-panel | join two panels | *The critical alarm names one machine. What is its temperature?* |
| Spatial layout | read schematic order | *Which equipment appears between B-123 and M-275?* |
| Anomaly detection | find a contradiction | *Which equipment displays a status that contradicts its readings?* |

Nineteen templates implement these. A template that cannot produce a well-posed question for
a given scenario is **rejected**, not faked — which is why the pipeline records 210+
rejections. Rejection is a first-class outcome.

---

## 8. Ground-truth calculation

The oracle is deterministic code. It never calls a model. Every calculator raises when the
scenario cannot support a unique answer:

- `highest_metric_equipment` rejects when the top two readings are within 0.2.
- `largest_trend_change` rejects when the top two increases differ by less than 0.4.
- `exceeds_critical` rejects unless exactly one machine is above the threshold.

This is what makes "the answer is unique" a measured property rather than an assumption.

---

## 9. Independent rendered-image validation

This is the core design decision. Two views of one scenario exist:

```
Scenario (authoritative)          ScenarioView (recovered)
  equipment, readings,     ──►      DOM text, chart geometry inverted
  thresholds, alarms,               through the published axis mapping,
  history, production               schematic order from bounding boxes
        │                                    │
        └────────► same oracle ◄─────────────┘
                        │
              answers must agree
```

Reading chart values from the generator's own series would be a **copy, not a check**, and
would pass even when the chart is drawn wrong. The validator instead inverts the y-axis
mapping published on the rendered SVG, so a chart plotted incorrectly produces a different
answer and the task is rejected.

This is not theoretical. It caught a real bug: `render_bar_chart` took `values[0]`, the
*first* point of a history series, so a bar chart of a history plotted the oldest reading. A
"highest current value" question was answered from the wrong end of the series. The chart
looked plausible and was self-consistent; only the independent derivation exposed it.

### The six checks

| # | Check | Recorded criterion |
|---|---|---|
| 1 | Option integrity | four unique options, exactly one correct |
| 2 | Answer leakage | the question never contains its answer |
| 3 | Evidence verification | bounds, area, ancestor clipping and sampled occlusion |
| 4 | Independent derivation | the answer recomputed from the page matches |
| 5 | Image integrity | the screenshot exists and its hash matches |
| 6 | Raster evidence heuristics | contrast, content and clipping risks in actual PNG crops |

Each check records its ID, implementation, version, inputs, timestamp and result. Raster
heuristic risks flag a task for review; an unreadable/missing PNG is an error. These checks
do not perform independent OCR. No human has approved the tasks.

The fresh audit rejected five historical tasks whose equipment readings were covered.
The renderer now prevents that 720p overlap and the factory rejects covered evidence.
Repainting produced pixel-identical images for 275/309 tasks. The remaining 34 use an
archived bar renderer that plotted the oldest history value instead of the latest. Those
images and their inference remain tied to the original hashes and require versioned
reevaluation. The current report does not silently substitute repaired images under old
predictions. These differences contribute to the 38 review flags.

---

## 10. Counterfactual validation

A question is genuinely visual only if two things hold:

- **Answer-changing:** changing the evidence it reads changes the answer.
- **Answer-invariant:** changing evidence it does not read leaves the answer alone.

The second direction is the one that distinguishes a question that reads its evidence from
one that merely correlates with it, and it was missing from the first implementation.

Measured: **18/18 answer-changing, 18/18 answer-invariant, 0 invalid, 0 failed, 0
exhausted**, with three examples per family per direction. The question stays fixed,
mutated evidence is rendered, and the oracle and painted-evidence verification agree.

A mutation that invalidates the template is recorded as `invalid` and never counted as a
success. Developing the suite exposed a mutation that moved a maintenance
note instead of adding one (breaking the two-machine precondition), and one that passed a
string where a `Status` enum was required. The eight additional targeted cases corrupt
the captured evidence manifest; they are not eight full screenshot rerenders.

---

## 11. Model evaluation

### What was actually run

| Model | Input mode | Requested / attempted | Correct / scorable | Incorrect | Abstained |
|---|---|---|---|---|---|
| Mirage (decision form) | constrained decision | 304 / 304 | 27 / 86 (31.4%) | 59 | 218 |
| Mirage (OCR) | OCR only | 304 / 304 | 9 / 25 (36.0%) | 16 | 279 |

These are **608 model-task attempts over the 304 accepted tasks**, 36 correct, 75 incorrect
and 497 abstained. The five audit-rejected tasks are excluded from every denominator and
counted as `excluded`, never as correct or incorrect. There are zero unparseable, timeout,
unsupported, provider-error or skipped records in these two historical runs. The old scorer
had incorrectly reclassified 505 explicit abstentions as unparseable; the correction log
records each recovery without changing raw output. Accuracy excludes abstentions; response
validity includes explicit abstentions.

Decision form: 95% Wilson accuracy interval **22.6–41.8%**, coverage **86/304 (28.3%)**,
exact match over all accepted tasks **27/304 (8.9%)**. OCR: interval **20.2–55.5%**,
coverage **25/304 (8.2%)**, exact match **9/304 (3.0%)**. These are different input modes,
not a ranking or a paired reasoning comparison. Historical metrics include the five tasks
the current audit rejects and do not establish an unseen-test result.

Latency uses **304 recorded inferences per mode**, including abstentions. Decision-form
median is **4,141 ms**, p95 **71,408 ms**; OCR median **6,835 ms**, p95 **11,441 ms**.
The accuracy populations are 86 and 25 respectively. Their denominators differ by design.

### A real question-conditioned vision model

A local vision model (`qwen2.5vl:3b` via Ollama) received the image, the question and the
four options — the only question-conditioned experiment in this release.

| Population | Correct / scorable | Accuracy | Coverage | Status |
|---|---|---|---|---|
| Published test split (references were public) | 7 / 21 | 33.3% | 25.0% | 63 provider aborts |
| Fresh held-out set, never published | 12 / 69 | 17.4% | 95.8% | 3 unparseable |

The fresh set was generated after the previous release: 72 tasks, 12 per family, 27 new
scenarios, **zero shared image hashes and zero shared scenario identifiers** with the
published dataset. On it the model answers 12 of 69 scorable tasks correctly (17.4%, 95% CI
10.2–28.0%). The interval includes the 25% random-choice reference, so the result does not
establish below-chance performance; it establishes that this model shows no reliable reading
ability on these dashboards. The 63 aborts
on the published split are Ollama's token-repeat limit; they are recorded as provider errors,
not as wrong answers.

**No frontier model was evaluated.** No API credentials were available in the build
environment. The adapter, its strict response schema and its parsing are implemented and
tested against a fake client. The actual held-out command selected **84 test tasks** and
recorded **zero predictions**, with `not_run` and the missing credential/model-ID reasons.

### Mirage's capability, verified rather than assumed

Probed against `cactus-compute` 4.3.1: passing `question=<q>` or `prompt=<q>` to `describe()`
returns output **byte-identical** to the call without them, and `extract(..., question=<q>)`
likewise. Mirage therefore cannot be question-conditioned. It is classified as
`CONSTRAINED_DECISION` / `OPTION_DISCRIMINATION`, and its OCR mode as a separate `OCR`
experiment. Neither is comparable with a reasoning run.

### Baselines

| Baseline | Accuracy |
|---|---|
| Random choice (4 options) | 25.0% |
| Most-common option | 1.3% |
| Answer-position balance | χ² = 2.573 (3 df) |

Mirage's conditional estimate is numerically above the 25% random-choice reference, but
its 95% interval includes 25%. Selective coverage and incompatible interfaces prevent a
stronger performance claim. Decision form abstained on **71.5%** of requested tasks.

---

## 12. Experimental findings

Three findings are supported by the data:

1. **The recorded Mirage interface is not question-conditioned.** Its 31.4% conditional
   accuracy measures option discrimination; the confidence interval includes the 25%
   reference rate.

2. **Abstention dominates.** Mirage produced a scorable answer on 86 of 304 accepted tasks. Any
   accuracy figure without its coverage is misleading, which is why both are reported
   together.

3. **The independent derivation is what makes the benchmark trustworthy.** It found a real
   renderer bug that no amount of reading the chart code would have surfaced.

4. **A real question-conditioned model shows no reliable reading ability on fresh data.** On a
   held-out set generated after the previous release, the vision model answered 12 of 69
   scorable tasks correctly (17.4%, 95% CI 10.2–28.0%). The interval includes the 25%
   random-choice reference, so this is not evidence of below-chance performance; it is
   evidence that a model which describes a dashboard fluently still does not read its values
   reliably.

What the data does **not** support: any claim that one model is better than another. The two
Mirage configurations are incompatible input modes, so the report emits **no cross-mode
paired comparison**.

---

## 13. Performance and limitations

- Rendering and local inference dominate runtime; no end-to-end wall-clock claim is made
  without a recorded timing artifact.
- Dashboards are synthetic; they are plausible operational interfaces, not real plant data.
- Mirage is a 51M-parameter local model; its results are a baseline, not a frontier
  comparison.
- Wilson intervals are wide at small n. Every figure carries its `n`.
- The raster checks are heuristics and flag for review rather than rejecting.
- No human review has been recorded, so the acceptance rate is reported as `n/a` rather than
  100%.
- Splits are scenario-disjoint: 202 development, 23 validation and 84 test tasks. Exact
  duplicates and the recorded perceptual-hash screen found no cross-split duplicates;
  this is not a proof of semantic independence.
- Test answers were previously public. The current static export withholds references,
  traces, evidence and answer-dependent test prediction records. A new undisclosed split
  is required for a future unseen-test claim.
- Materialized Python/TypeScript oracle and validation parity passes on all 309 tasks.
  Browser seed generation and rendering differ; byte-identical seeded parity is not claimed.

---

## 14. Reproducibility

Every run records a manifest: git commit, Python version, platform, dependency versions,
dataset fingerprint, task count, seed, and per-model settings including input mode. The
manifest refuses to overwrite a different run's manifest, so history is preserved.

```bash
# Generate 300+ tasks with family quotas
python -c "from opsight.generator.quota_pipeline import generate_to_quota; \
from opsight.generator.quotas import QuotaPlan; from pathlib import Path; \
generate_to_quota(QuotaPlan.uniform(50, max_scenarios=260), seed=42, output=Path('datasets/full'))"

# Validate
python -m opsight.cli validate --dataset datasets/full

# Evaluate
python -m opsight.cli evaluate --dataset datasets/full --models mirage,mirage-ocr \
  --output runs/final-submission

# Counterfactuals
python scripts/run_counterfactuals.py

# Canonical release and public reports
python scripts/build_release.py
python scripts/audit_splits.py
python scripts/verify_parity.py

# Tests
python -m pytest tests -q --junitxml=reports/release/tests.xml

# Website, route/theme/leakage QA, and editable template deck
npm --prefix web run build
python scripts/qa_web.py
python scripts/build_deck.py
```

Generation, validation, reference-answer calculation and the test suite all run **without
any paid API key**. Credentials are only needed for live frontier evaluation.

---

## 15. Future work

- Execute a frontier multimodal evaluation when credentials are available. The adapter is
  written and tested; only the run is missing.
- Record human review. The workflow and the seeded review pack exist; the decisions do not.
- Add anomaly kinds beyond status mismatch (alarm and trend mismatches are schema-supported
  but not generated).
- Extend the raster checks with an independent OCR pass to verify that rendered text is
  recoverable, not merely high-contrast.
