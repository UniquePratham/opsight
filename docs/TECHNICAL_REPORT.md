# OpsSight — Technical Report

**Team:** The Silicon OGs · **Track:** Innodata AI Hackathon, Visual Task Factory
**Live:** https://opsight-benchmark.vercel.app · **Repository:** https://github.com/UniquePratham/opsight

---

## 1. Executive summary

OpsSight is a benchmark factory for visual reasoning over industrial operational dashboards.
It generates synthetic plant dashboards, derives questions from them, computes every
reference answer deterministically, and then **proves that each answer is recoverable from
the rendered screenshot** before the task is published.

The contribution is not the dashboard. It is the ability to prove that a model's answer is
correct or incorrect using independently verified visual evidence.

Measured on the current dataset:

| Figure | Value |
|---|---|
| Tasks | 309 |
| Scenarios | 130+ |
| Families | 6, each with 50+ tasks |
| Validated | 309 / 309 |
| Mutation tests | 7 / 7 detected |
| Counterfactuals | 12 / 12 (6 changing, 6 invariant) |
| Held-out test split | 89 tasks, 12+ per family |
| Random-choice floor | 25.0% |
| Answer-position balance | uniform (χ² = 2.56, 3 df) |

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

Real plant dashboards cannot be published: they carry operational data. Synthetic generation
gives three properties a real dataset cannot:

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

| # | Check | What it proves |
|---|---|---|
| 1 | Option integrity | four unique options, exactly one correct |
| 2 | Answer leakage | the question never contains its answer |
| 3 | Evidence verification | every declared region was painted and is visible |
| 4 | Independent derivation | the answer recomputed from the page matches |
| 5 | Image integrity | the screenshot exists and its hash matches |
| 6 | Raster legibility | the region is legible in the actual PNG |

Check 6 is deliberately a **warning**, not an error: a raster heuristic is weaker evidence
than the DOM re-derivation, so it flags for review rather than rejecting a task the oracle
can still answer.

---

## 10. Counterfactual validation

A question is genuinely visual only if two things hold:

- **Answer-changing:** changing the evidence it reads changes the answer.
- **Answer-invariant:** changing evidence it does not read leaves the answer alone.

The second direction is the one that distinguishes a question that reads its evidence from
one that merely correlates with it, and it was missing from the first implementation.

Measured: **6/6 answer-changing, 6/6 answer-invariant, 0 invalid, 0 failed**, with both
directions covered in all six families.

A mutation that invalidates the template is recorded as `invalid` and never counted as a
success. Getting to 6/6 required fixing two real bugs: a mutation that moved a maintenance
note instead of adding one (breaking the two-machine precondition), and one that passed a
string where a `Status` enum was required.

---

## 11. Model evaluation

### What was actually run

| Model | Input mode | Experiment kind | Tasks | Scorable | Correct |
|---|---|---|---|---|---|
| Mirage (decision form) | constrained decision | option discrimination | 309 | 88 | 29 (33.0%) |
| Mirage (OCR) | OCR only | OCR | 309 | 25 | 9 (36.0%) |

**No frontier model was evaluated.** No API credentials were available in the build
environment. The adapter, its strict response schema and its parsing are implemented and
tested against a fake client, but the run reports `not_run` rather than a fabricated metric.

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
| Answer-position balance | uniform, χ² = 2.56 (3 df) |

Mirage's 33.0% is **8 points above chance** on 88 scorable predictions. That is a real but
modest signal, and the coverage figure (88 of 309) is the more important number: it abstained
on 71% of tasks.

---

## 12. Experimental findings

Three findings are supported by the data:

1. **A compact on-device model can discriminate options above chance, but cannot be
   question-conditioned.** Mirage scores 33.0% against a 25% floor, but its interface takes
   no question, so the result measures option discrimination rather than reasoning.

2. **Abstention dominates.** Mirage produced a scorable answer on 88 of 309 tasks. Any
   accuracy figure without its coverage is misleading, which is why both are reported
   together.

3. **The independent derivation is what makes the benchmark trustworthy.** It found a real
   renderer bug that no amount of reading the chart code would have surfaced.

What the data does **not** support: any claim that one model is better than another. The two
Mirage configurations share only a handful of scorable tasks, so the paired comparison
correctly reports **not comparable**.

---

## 13. Performance and limitations

- Generation of 309 tasks takes roughly 25 minutes, dominated by Playwright rendering.
- A full Mirage evaluation takes roughly 2 hours on CPU.
- Dashboards are synthetic; they are plausible operational interfaces, not real plant data.
- Mirage is a 51M-parameter local model; its results are a baseline, not a frontier
  comparison.
- Wilson intervals are wide at small n. Every figure carries its `n`.
- The raster checks are heuristics and flag for review rather than rejecting.
- No human review has been recorded, so the acceptance rate is reported as `n/a` rather than
  100%.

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

# Research bundle the site consumes
python -c "from opsight.reporting.research import build_research_bundle; from pathlib import Path; \
build_research_bundle(Path('datasets/full'), run_path=Path('runs/final-submission/run.json'), \
counterfactual_path=Path('reports/counterfactual/counterfactual.json'), \
output=Path('reports/research'), seed=42)"

# Tests
python -m pytest tests -q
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
