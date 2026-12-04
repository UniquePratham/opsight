# Final stabilization audit

Baseline: `e6d9fa7` on `main`, clean worktree. Remote:
`https://github.com/UniquePratham/opsight.git`. Inspected 4 December 2026.

## Verified baseline

- Python package: `src/opsight`; independent browser implementation:
  `web/src/lib/opsight`; Next.js static export in `web/next.config.mjs`.
- `py -3.12 -m pytest -q`: **241 passed, 1 skipped**. The unqualified
  `python` command resolves to LibreOffice's interpreter and has no pytest;
  use the Python launcher explicitly on this workstation.
- `datasets/full` has 309 tasks; `datasets/demo` has 120. The latter is
  committed. Full-data outputs, private runs and review artifacts are ignored.
- Six families, 19 templates, six layouts, four dashboard themes, three
  resolutions; deterministic oracle, DOM re-derivation, raster heuristics,
  mutation tests, two-direction counterfactual engine and working Studio exist.
- `runs/final-submission/run.json` contains 309 records for each Mirage mode.
  Constrained decision: 29/88 correct/scorable; OCR: 9/25. These are separate
  input modes, not directly comparable reasoning experiments.
- `runs/latest/run.json` and `reports/latest/report.json` still contain the
  original 120-task run. It is also preserved in `runs/legacy-120`.
- The live Evaluation route reproduces the defect: 120-task figures at the
  top, 309-task figures below. Passing baseline tests did not check both
  branches of the prepared data.
- No OpenAI/Gemini model or credential variables are configured in this
  process; no project `.env` exists. No credential values were printed.

## Confirmed defects and required work

| Defect | Location | Required correction |
|---|---|---|
| Two active metric sources | `web/scripts/prepare-data.mjs`, `reports/latest`, `reports/research` | Derive every active model summary from the same raw run; reject disagreements at build time |
| Fingerprint covers IDs/images but not questions/options/truth | `evaluation/manifest.py` | Bind canonical benchmark version to complete task content and verified image hashes |
| Unknown/duplicate predictions silently accepted | `evaluation/metrics.py` | Reject bad accounting and distinguish requested, attempted and not-run populations |
| Research drops mode metadata | `reporting/research.py` | Carry actual capability declarations and prohibit comparisons across modes |
| Held-out answers shipped to clients | `web/src/data/dataset.json`, task-detail routes | Redact at export boundary, provide an allowlisted input artifact, evaluator-only scoring, export/bundle leak tests |
| Existing test answers already public | Published task pages and JS bundle | Record disclosure honestly; hiding them now does not make the historical split undisclosed |
| Structured response schema never sent | `adapters/openai_compatible.py`, `adapters/gemini.py` | Send provider schemas, handle abstention and provider error envelopes, test requests |
| Raster failures are warnings and exceptions can be approved | `validation/task_quality.py` | Record per-check execution and flag/reject failed evidence; describe heuristic limits accurately |
| No actual cross-runtime parity run | `validation/parity.py` | Run TypeScript against materialized Python fixtures and report generator differences |
| Only one counterfactual per family/direction | `scripts/run_counterfactuals.py` | Run three per family/direction; verify unchanged question and rendered evidence |
| Review generator overwrites decisions | `scripts/build_review_pack.py` | Preserve append-only review log; add crops and evaluator-only workflow |
| Deck reads stale report | `scripts/build_deck.py` | Build from canonical release, export and inspect PDF |
| Dead lint command | `web/package.json` | Use existing TypeScript compiler with `--noEmit` |

## Dependencies and execution order

1. Canonical benchmark manifest and recomputed metrics, then build consistency.
2. Public/private artifact boundary and protected scoring, before any new model run.
3. Frontier request contract and credential check; report an unrun experiment if blocked.
4. Mirage provenance, validation execution registry and actual PNG evidence.
5. Pending human-review pack; never infer human approval from automated checks.
6. Expanded counterfactual/mutation evidence, split and parity verification.
7. Safe website/report downloads, technical report, template deck/PDF and real demo.
8. Full tests, production build, leakage and browser checks, coherent commits,
   deployment verification and an explicit handover of any remaining blockers.

This audit is a baseline record, not a claim that these corrections have run.
Final outcomes are recorded in the release report and acceptance artifacts.
