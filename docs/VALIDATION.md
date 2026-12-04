# Validation

## The claim being tested

> Every task's reference answer is derivable from the rendered screenshot alone.

This is not assumed. It is measured, and a task that fails the measurement is rejected rather
than shipped.

## The six Python checks

`validate_package` records six registered checks per task, including implementation,
version, inputs, timestamp and outcome. Studio has five DOM-level checks; it does not
capture a PNG or run raster heuristics.

### 1. Option integrity

- Exactly four options.
- All options distinct.
- The correct answer appears among them.
- The correct answer appears exactly once.

### 2. Answer leakage

The question text must not contain the answer. A question that names its own answer is
answerable without looking at the image.

### 3. Evidence regions

Every declared evidence region must:

- resolve to an element that was actually rendered,
- be visible (non-zero box, not `display: none`, not `visibility: hidden`),
- lie inside the image bounds,
- have non-zero area,
- avoid ancestor clipping and sampled hit-test occlusion.

A task that declares no evidence regions at all is invalid: it makes no claim about what
supports its answer.

### 4. Independent re-derivation

This is the check that makes the validation meaningful.

`view_from_manifest` rebuilds a `ScenarioView` using only painted artefacts:

| Fact | Recovered from |
|---|---|
| Equipment readings | `equip-<id>-<metric>` element text |
| Status labels | `equip-<id>-status` element text |
| Thresholds | `threshold-<metric>-warning` / `-critical` element text |
| Schematic order | `schematic-node-*` bounding boxes, sorted by painted position |
| Alarms | `alarm-<n>-equipment` / `-message` element text |
| Maintenance | `maintenance-<n>-equipment` element text |
| Chart series | SVG polyline points inverted through the published y-axis mapping |
| Anomalies | Derived by comparing displayed status against readings and thresholds |

The task's own oracle then runs over this view. The result must match the recorded answer.

If the DOM cannot be read back at all, the task is invalid (`dom_unreadable`). If the DOM
supports the question but implies a different answer, the task is invalid
(`dom_answer_mismatch`). If the DOM cannot support the question, the task is invalid
(`dom_answer_unavailable`).

### 5. Image integrity

The screenshot must exist and its SHA-256 must match the manifest. A task whose image changed
after generation is no longer the task that was validated.

### 6. Raster evidence heuristics

Actual PNG crops are checked for area, content, contrast and clipping risks. A risk is a
review flag, not a human approval. An unreadable image is an error. These checks do not
perform independent OCR and do not prove semantic text recovery.

## Chart inversion

Charts publish their y-axis mapping on the SVG element:

```html
<svg class="chart" data-element-id="chart-multi-temperature"
     data-y-min="38.2" data-y-max="96.4"
     data-plot-top="26" data-plot-height="102">
```

A plotted point's value is therefore recoverable from its pixel position:

```
value = y_max - (y - plot_top) / plot_height * (y_max - y_min)
```

This is a genuine read of the rendered geometry, not a copy of the generator's series. A chart
that is drawn incorrectly will produce a different answer from the scenario, and the task will
be rejected.

## Mutation testing

Seven deliberate breaks are applied to a task copy. The validator must catch each one. A
surviving mutation is a blind spot in the validator, which is a real defect in the benchmark.

| Mutation | What it breaks | Expected detection |
|---|---|---|
| `answer_swapped` | Reference answer replaced with a distractor | `dom_answer_mismatch` |
| `option_duplicated` | One option duplicated | `option_duplicate` |
| `answer_leaked` | Answer appended to the question | `answer_leak` |
| `evidence_dropped` | All evidence regions removed | `evidence_missing` |
| `evidence_degenerate` | Every bounding box collapsed to zero area | `evidence_degenerate` |
| `image_hash_corrupted` | Recorded hash corrupted | `image_hash_mismatch` |
| `rendered_value_corrupted` | Painted evidence changed | `dom_answer_mismatch` / `dom_answer_unavailable` |

### The rendered-value mutation is template-aware

Different families read different parts of the page. Corrupting a sensor reading for a
schematic question would be a semantic no-op and would hide a real blind spot. The mutation
therefore targets what the question actually uses:

| Template family | Mutation |
|---|---|
| Schematic questions | Swap the answer's node with the leftmost node |
| Chart questions | Flatten the answer's plotted series |
| Alarm questions | Point the first alarm row at a different machine |
| Reading questions | Drive the answer's own reading to `0.1` |

A swap is used for the schematic rather than a move, because the DOM view derives order from
painted geometry: moving a node to the far right can leave its ordinal position unchanged when
it was already last.

### Current coverage

Release audit: **7/7 standard and 8/8 targeted mutations detected**. The targeted cases
corrupt the captured manifest; they are not eight full screenshot rerenders.

## Counterfactual sensitivity

A question is genuinely visual only if changing the visual evidence changes the answer.

Each sampled task is re-rendered with the evidence its own question depends on deliberately
altered:

| Template | Mutation |
|---|---|
| Schematic questions | Swap the relevant nodes to change the fixed question's answer |
| `vibration_with_maintenance` | Add another maintained machine above the current leader |
| `exact_reading` | Raise that machine's reading by 35% |
| Metric-comparison questions | Swap the metric leader with the runner-up |

The same template is then re-run against the mutated scenario. The reference answer must
change.

The answer-invariant direction changes irrelevant evidence while preserving the answer.
Measured: **18/18 changing and 18/18 invariant**, three examples per family per direction,
zero invalid, failed or exhausted cases. Every case preserves the question and verifies
the rerendered evidence.

A pair whose answer does not change is reported, not hidden. Two legitimate outcomes exist:

- The template is no longer well-posed on the mutated evidence (for example, the mutation made
  two series equally decreasing). This is reported as "template no longer applicable".
- The mutation happened to preserve the answer (for example, reversing a schematic that is
  symmetric for that particular adjacency). This is reported as unchanged.

## What validation does not prove

- It does not prove the question is *interesting*. A trivially easy question can be perfectly
  valid. Difficulty is a separate axis, recorded per task.
- It does not prove the question is unambiguous to a human reader. It proves the answer is
  unique under the oracle's definition.
- It does not prove semantic text recovery or human legibility at every resolution. DOM
  derivation and PNG heuristics are complementary checks; human review remains pending.
