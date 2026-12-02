# Architecture

## The five-stage separation

```
                 ┌──────────────────────┐
                 │  scenario generation │   generator/
                 │  (seed -> Scenario)  │
                 └──────────┬───────────┘
                            │ Scenario (authoritative ground truth)
                            ▼
                 ┌──────────────────────┐
                 │      rendering       │   renderer/
                 │  (Scenario -> PNG +  │
                 │   RenderManifest)    │
                 └──────────┬───────────┘
                            │ RenderManifest (what was actually painted)
                            ▼
                 ┌──────────────────────┐
                 │ question generation  │   questions/
                 │ (Scenario -> Task)   │
                 └──────────┬───────────┘
                            │ Task (public: question + options)
                            ▼
                 ┌──────────────────────┐
                 │ reference calculation│   questions/oracle.py
                 │ (ScenarioView -> str)│
                 └──────────┬───────────┘
                            │ GroundTruth (hidden)
                            ▼
                 ┌──────────────────────┐
                 │      validation      │   validation/
                 │ (Task + DOM -> valid)│
                 └──────────────────────┘
```

Each arrow is a data contract, not a function call. That is what makes the stages
independently testable and what makes the validation check meaningful: the validator does not
trust the generator, it re-derives the answer from the rendered page.

## Module map

| Module | Responsibility |
|---|---|
| `schemas.py` | Every data contract: `Scenario`, `ScenarioView`, `Task`, `GroundTruth`, `RenderManifest`, `Prediction` |
| `config.py` | YAML + `.env` loading, structured JSON logging |
| `generator/` | Deterministic scenario generation |
| `generator/seed.py` | Named, reproducible random streams |
| `generator/equipment.py` | Equipment catalogue and identity allocation |
| `generator/sensors.py` | Thresholds, readings, history series |
| `generator/alarms.py` | Alarms, maintenance notes, injected anomalies |
| `generator/scenarios.py` | The scenario assembly and the variation planner |
| `renderer/` | HTML + CSS + SVG dashboard rendering |
| `renderer/theme.py` | Four palettes; every colour comes from here |
| `renderer/charts.py` | Inline SVG line and bar charts with published axis mappings |
| `renderer/components.py` | Panels, cards, tables, schematic |
| `renderer/layouts/` | Six materially different layouts |
| `renderer/styles.py` | The single stylesheet, generated from a palette |
| `renderer/screenshot.py` | Playwright capture, DOM manifest extraction, overflow gate |
| `questions/` | Question templates, distractors, oracle |
| `questions/templates.py` | 19 templates across six families |
| `questions/oracle.py` | Deterministic answer calculation |
| `questions/distractors.py` | Plausible, non-correct distractor generation |
| `questions/factory.py` | Task assembly, option shuffling, evidence resolution |
| `validation/` | Independent verification |
| `validation/evidence.py` | `view_from_manifest`: rebuild the scenario view from the DOM |
| `validation/task_quality.py` | The five validation checks |
| `validation/mutation.py` | Seven deliberate breaks the validator must catch |
| `validation/counterfactual.py` | Evidence-altering pairs |
| `adapters/` | Model integrations |
| `adapters/base.py` | The `VisionModelAdapter` contract and answer normalisation |
| `adapters/mirage.py` | Local Mirage, decision-form and OCR modes |
| `adapters/openai_compatible.py` | Any `/chat/completions` vision endpoint |
| `adapters/gemini.py` | Google Generative Language API |
| `adapters/mock.py` | Deterministic adapter for tests |
| `evaluation/` | Scoring, metrics, failure analysis |
| `evaluation/scorer.py` | The only place correctness is decided |
| `evaluation/metrics.py` | Rates with Wilson intervals, grouped by every axis |
| `evaluation/runner.py` | Runs adapters, records skipped models honestly |
| `evaluation/analysis.py` | Failure classification from task metadata |
| `reporting/` | Charts, HTML report, JSON export |
| `pipeline.py` | The end-to-end orchestration |
| `dataset.py` | On-disk persistence and the public/hidden split |
| `cli.py` | Typer commands |

## Two views of one scenario

The central design decision is that a scenario has two projections:

**`Scenario`** — the authoritative record. Contains everything, including the injected
anomaly and the generator version. Never shown to a model.

**`ScenarioView`** — the reduced set of facts a question may depend on. It can be built two
ways:

```python
scenario.view()                    # from the scenario JSON
ScenarioView.from_manifest(manifest)  # from the rendered DOM
```

Answer calculators run against `ScenarioView`, so the same function can be executed over both
projections. Agreement between them is the operational definition of "the answer is visible in
the image".

## How the DOM view is reconstructed

`view_from_manifest` reads only painted artefacts:

| Fact | Source |
|---|---|
| Equipment readings | `equip-<id>-<metric>` element text |
| Status labels | `equip-<id>-status` element text |
| Thresholds | `threshold-<metric>-warning` / `-critical` element text |
| Schematic order | `schematic-node-*` bounding boxes, sorted by painted position |
| Alarms | `alarm-<n>-equipment` / `-message` element text |
| Maintenance | `maintenance-<n>-equipment` element text |
| Chart series | SVG polyline points inverted through the published y-axis mapping |
| Anomalies | Derived by comparing displayed status against the readings and thresholds |

Chart inversion is a genuine read of the rendered geometry. Each chart publishes
`data-y-min`, `data-y-max`, `data-plot-top` and `data-plot-height` on its SVG element, so a
plotted point's value is recoverable from its pixel position:

```
value = y_max - (y - plot_top) / plot_height * (y_max - y_min)
```

## Determinism

Every random decision flows through a `SeedStream` derived from `(scenario_seed, purpose)`.
Naming the purpose means adding a new consumer later cannot shift the numbers an existing
consumer sees, so old datasets stay reproducible after a code change.

The same seed and configuration reproduce the same scenario, the same questions and the same
reference answers. The screenshot is byte-identical on the same host; across hosts, font
fallback changes glyph metrics but not the scenario, question or answer.

## Failure modes that are caught at the source

| Failure | Caught by |
|---|---|
| A layout omits the threshold table | `LayoutInvariantError` in `build_html` |
| Dashboard content escapes the viewport | `RenderOverflowError` in `render_scenario` |
| A question depends on an unrendered chart | `TemplateRejected` via `require_rendered` |
| A question has no unique answer | `TemplateRejected` from the oracle's ambiguity checks |
| The painted page disagrees with the scenario | `dom_answer_mismatch` in validation |
| A model call fails | Recorded as `timeout` / `provider_error`, never as `incorrect` |
