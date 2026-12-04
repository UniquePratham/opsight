# Methodology

## 1. Scenario generation

A scenario is a pure function of `(seed, scenario_id, config)`. It never renders, never asks a
question and never computes an answer.

### Ordering matters

Thresholds are generated **before** readings, so readings can be placed deliberately into
normal, warning and critical bands. That ordering is what makes threshold questions well-posed:
the generator knows which machine is in which band, and the answer calculator re-derives it
from the displayed numbers rather than from the generator's intent.

### Readings are rounded before status is derived

A reading is rounded to its display precision first, then classified against the thresholds.
The number on screen and the number in the answer are therefore the same number. Without this
step a reading of `89.96` could display as `90.0` while being classified as below a `90.0`
threshold.

### History ends at the current reading

Each history series is generated backwards from the displayed current value, so a chart and a
numeric tile can never disagree. A trend question therefore has exactly one answer.

### Anomalies are recorded, not hidden

An injected inconsistency is stored in `scenario.anomalies` with its displayed and implied
values. The validator can distinguish a designed inconsistency from a generation defect
because the designed one is written down.

## 2. Rendering

### One stylesheet, four palettes

Every colour comes from a `Palette` dataclass. A theme is a real theme rather than a background
swap, and the validator can reason about contrast without special-casing a layout.

### Charts are real SVG geometry

Charts are emitted as SVG with axis labels, gridlines and tick values. A model has to read the
plotted line against the axis rather than a number printed next to it. Each chart publishes its
y-axis mapping on the SVG element so the validator can invert the geometry.

### Layouts are information architectures

The six layouts move panels, change the equipment presentation, and place the schematic and
charts in different regions. They are not re-skins of one template.

### Structural invariants

Every layout must paint `panel-thresholds`, `panel-equipment` and `panel-schematic`. Without
the threshold table the rendered DOM cannot be rebuilt into a scenario view, so every task on
that dashboard would be unverifiable. `build_html` raises `LayoutInvariantError` if a layout
omits one.

### The overflow gate

`render_scenario` measures every painted element against the viewport and raises
`RenderOverflowError` if any escapes it. A clipped dashboard silently produces tasks whose
evidence is not in the screenshot — the exact failure the validator exists to prevent — so it
is caught at the source.

## 3. Question generation

### Templates declare, they do not assume

A template declares its family, difficulty, question text, answer calculator, distractors and
evidence requirements. The factory tries templates in a shuffled order and **rejects** any that
cannot produce a well-posed question for this scenario.

A scenario with no anomaly yields no anomaly questions. A layout that does not paint a
particular chart yields no questions about that chart. Rejection is a first-class outcome, not
an error.

### Ambiguity is rejected, not guessed

Every oracle that selects an extreme checks its margin:

- `highest_metric_equipment` rejects when the top two readings are within 0.2.
- `largest_trend_change` rejects when the top two increases differ by less than 0.4.
- `highest_vibration_with_maintenance` rejects when fewer than two machines are in the
  maintenance queue, because the vibration comparison would be trivial.

A question with two defensible answers is worse than no question.

### Distractors are plausible

Distractors are drawn from the same value space as the answer:

- Equipment distractors prefer identifiers that share a prefix or digits (`P-204` vs `P-240`).
- Numeric distractors mix near-misses with **real readings from other machines**, so a
  distractor cannot be rejected on plausibility alone.
- Threshold boundaries are included as numeric distractors.

### No leakage

Options are shuffled with a reproducible stream, so option order carries no signal. The task
ID, filename and public metadata never encode the answer. The validator checks that the
question text does not contain the answer.

## 4. Reference calculation

Every answer is computed by deterministic Python over a `ScenarioView`. No LLM is involved in
producing a reference answer.

The same functions run twice during validation: once over the view built from the scenario
JSON, and once over the view rebuilt from the rendered DOM. Agreement is the operational
definition of "the answer is visible in the image".

## 5. Evaluation

### Status taxonomy

| Status | Meaning | Counted in accuracy? |
|---|---|---|
| `correct` | Answer matched the reference | Yes |
| `incorrect` | Answer did not match | Yes |
| `abstained` | Explicit refusal or ambiguous OCR option match | No |
| `unparseable` | Response could not be mapped to an option | No |
| `timeout` | Request exceeded the timeout | No |
| `unsupported` | Adapter cannot represent this task | No |
| `provider_error` | HTTP or transport failure | No |
| `skipped` | Credentials or runtime absent | No |

Accuracy is `correct / (correct + incorrect)`. An infrastructure failure is never a wrong
answer.

### Metrics

Every metric reports its sample size and a Wilson score interval:

- Overall accuracy
- Accuracy by family, difficulty, layout, resolution, complexity, cross-panel vs single-panel
- Invalid output rate, failure rate, unsupported rate
- Mean, median and p95 latency
- Estimated cost, when the operator supplies pricing
- Confusion matrix of expected vs predicted answers

Wilson intervals are used rather than the normal approximation because they stay inside
`[0, 1]` and behave sensibly at small `n`, which is the common case in a hackathon-sized
benchmark.

### Failure analysis

Error taxonomy labels are family-based heuristics, not causal diagnoses of the model.
Abstentions and infrastructure failures are separate from incorrect answers:

| Family | Category |
|---|---|
| `ocr_identification` | OCR failure |
| `threshold_reasoning` | Threshold reasoning error |
| `chart_trend` | Chart interpretation error |
| `cross_panel` | Multi-panel reasoning error |
| `spatial_layout` | Spatial reasoning error |
| `anomaly_detection` | Inconsistency detection error |
| unparseable | Output formatting error |
| timeout / provider error | Infrastructure failure (not a model error) |

## 6. Reproducibility

The same seed and configuration reproduce the same scenario, questions and answers. The
screenshot is byte-identical on the same host.

Across hosts, font fallback changes glyph metrics. A host without Inter falls back to Segoe UI
or Arial. This changes the pixels but not the scenario, the question or the reference answer,
because no question depends on a glyph's exact shape.

## 7. Assumptions

- Equipment identifiers are drawn per scenario; no ID is permanently bound to a type or status.
- Thresholds are facility-wide and displayed on the dashboard, so a threshold question is
  answerable from the image alone.
- The schematic is a left-to-right process order; "between" and "position" questions rely on
  that convention being visible in the layout.
- A dashboard is a monitoring interface, not a control interface. No task asks the model to
  take an action.
