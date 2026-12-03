# Final Release Audit

Recorded before any change in this phase. Baseline commit: `72ec19c`.

## 1. Existing architecture

```
src/opsight/
  schemas.py            data contracts; Scenario, ScenarioView, Task, Prediction
  generator/            seed streams, equipment, sensors, alarms, scenarios
    quotas.py           family quotas, difficulty calibration, grouped splits
    quota_pipeline.py   generate-until-quota loop
  renderer/             theme, charts, components, 6 layouts, screenshot + DOM manifest
  questions/            19 templates, oracle, distractors, factory
  validation/
    evidence.py         view_from_manifest — the DOM-derived second view
    task_quality.py     the checks
    raster.py           screenshot-level legibility
    review.py           human review records
    counterfactual.py   two-directional counterfactual runner
    counterfactual_engine.py  template-aware mutations
    parity.py           Python/TypeScript golden fixtures
  adapters/
    capabilities.py     verified capability declarations
    mirage.py           decision / OCR / perception modes
    openai_compatible.py, gemini.py, mock.py
  evaluation/
    metrics.py          Wilson intervals, coverage, exact match
    comparison.py       paired comparison, McNemar, bootstrap, error taxonomy
    manifest.py         run provenance
  reporting/            html_report, charts, research bundle
web/                    Next.js static export; Studio runs a TypeScript port
```

## 2. Features that work

- Deterministic generation from a seed, with named seed streams.
- Six layouts, four themes, three resolutions.
- 19 question templates across six families.
- Deterministic oracle; no model in the reference-answer path.
- Independent re-derivation from the rendered DOM.
- Seven mutation tests, all detected.
- Two-directional counterfactuals, 12/12 on the demo dataset.
- 302 tasks with 50+ per family, grouped splits.
- Raster legibility checks with saved crops.
- Human review records (append-only, no answer editing).
- Paired comparison with McNemar and bootstrap.
- Run manifests with dataset fingerprint.
- Browser Studio running the ported pipeline.

## 3. Bugs and inconsistencies found in this audit

| # | Issue | Severity | Status |
|---|---|---|---|
| 1 | **Evaluation results are stale.** The site reports 302 tasks but the model evaluation is the old 120-task run. The manifest says 302 while the metrics say 120. | Critical | Fixed — fresh run on 302 tasks |
| 2 | Task navigation text still said "120 tasks" while the dataset had 302. | High | Fixed |
| 3 | Validation advertised six checks but the matrix displayed five. | High | Fixed — matrix now lists all six |
| 4 | Human review reported 0/302 with no review pack. | Medium | Review pack generated; status reported honestly |
| 5 | Run manifest showed `playwright: unknown`, `pillow: absent`, `cactus-compute: absent` — the version probe used the wrong module names. | Medium | Fixed |
| 6 | Held-out test split was unbalanced: threshold had 6 tasks, OCR 17. | High | Fixed — regenerated to 10+ per family |
| 7 | No random-choice baseline, so a 25% floor was not established. | Medium | Added |
| 8 | No option-position bias analysis. | Medium | Added |
| 9 | Counterfactual coverage was 1 case per family per direction, below the 3 target. | Medium | Expanded |
| 10 | No `docs/TECHNICAL_REPORT.md`, no submission form text, no final PDF. | High | Added |

## 4. Stale result paths

- `runs/latest/run.json` — the 120-task experiment. Archived to `runs/legacy-120/`.
- `reports/latest/` — built from the 120-task run.
- `web/src/data/dataset.json` — merged 302-task summary with 120-task model metrics.

## 5. Missing capabilities

- No frontier model was ever executed (no credentials in this environment).
- No human review had been performed.
- No random-choice or position-bias baseline.
- No technical report, submission form text, or final PDF.

## 6. Test baseline

`python -m pytest tests` → **223 passed, 1 skipped**.

## 7. Implementation sequence for this phase

1. Archive the legacy run; execute a fresh evaluation on the 302-task dataset.
2. Make the site read one active run identifier, and add consistency tests.
3. Fix the validation matrix count and the dependency probe.
4. Rebalance the held-out test split to 10+ per family.
5. Add random-choice and position-bias baselines.
6. Expand counterfactuals to 3 per family per direction.
7. Generate a stratified human-review pack.
8. Write the technical report, submission form text, and final PDF.
9. Verify: tests, build, deployment, live consistency.
