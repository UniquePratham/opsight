# OpsSight release handover

Release `opsight-final-001`, fingerprint `67ba0cafbc2d637d34afc03248022a0b`.
Active historical run: `run-20261203-161650-rescored-v2`.

## Verified artifacts

| Area | Executed result |
|---|---|
| Canonical benchmark | 309 generated tasks, 136 scenarios; 304 accepted, 5 rejected |
| Historical baseline accounting | 304 accepted tasks per mode; 608 attempts, 36 correct, 75 incorrect, 497 abstained |
| Decision form | 27/86 correct, 31.4%; coverage 86/304; latency n=304 |
| OCR matching | 9/25 correct, 36.0%; coverage 25/304; latency n=304 |
| Question-conditioned vision model | Fresh held-out: 12/69 (17.4%); published split: 7/21 (33.3%) |
| Fresh held-out set | 72 tasks, 12 per family, 27 new scenarios, zero shared images or scenario IDs |
| Current validation | 304 valid, 5 rejected for covered readings; 38 review flags |
| Flagged-task review | 38/38 reviewed by model inspection: 34 approved, 4 still need a human |
| Repainting | 275/309 pixel-identical; 34 archived bar-render differences retained |
| Sensitivity | 18/18 changing and 18/18 invariant, fixed questions and rendered evidence |
| Mutation audit | 7/7 standard and 8/8 targeted manifest corruptions detected |
| Splits | 202 development, 23 validation, 84 test; scenario-disjoint |
| Materialized parity | 309/309 answers and DOM-validation verdicts match across Python/TypeScript |
| Python tests | 263 passed, 1 skipped; no failures or errors |
| Production build | 317 static pages; TypeScript check passes |
| Browser QA | 40 full-page captures, desktop/mobile, Light/Dark, navigation and System control |
| Public protection | 84 protected HTML routes checked; references and answer-dependent predictions withheld |
| Studio | Real quick run: 12/12 valid tasks, 7/7 mutation types detected; JSON export verified |
| PowerPoint | 13 official-template slides; editable text/diagrams, notes and native fade transitions |
| Deck QA | Template-baselined XML validation, full rendered review and hash-bound model review receipt pass |
| PDF | 13 pages; required figures match; no text outside slide bounds |
| Demo | Actual 209.96-second browser recording, 16 captioned scenes, no narration; zero browser errors |
| Form text | Prototype 721 characters; technology 727; each below 1,024 |

The website keeps its existing technical research design, real dashboard hero, Light/Dark/
System controls, six-section overview, pipeline, ScenarioView explanation and Studio.
Report downloads, section numbering, prediction accounting and rejection labels were
corrected. The live Studio regression came from concatenated alarm span text; severity is
now read from its painted leaf element, with legacy captured manifests supported.

## Files for submission

- [PowerPoint](../OpsSight_Submission.pptx)
- [PDF](../OpsSight_Innodata_Final_Submission.pdf)
- [Captioned demo](../OpsSight_Demo.mp4)
- [Technical report](TECHNICAL_REPORT.md)
- [Form fields and download URLs](SUBMISSION_FORM.md)

Public copies are packaged under `web/public/submission/`. The local artifact receipt is
`reports/release/submission.json`; the demo receipt is `reports/demo-recording/receipt.json`.
Deck inspection is a **model review**, distinct from the unperformed human task review.

## Deployment

Target: https://opsight-benchmark.vercel.app/ and its working `/studio/` route.
Vercel project: `opsight`, project root `web`, Next.js static export. The repository is
public, verified anonymously through the GitHub web page. The verified code commit is
`7caa892e7b1f7abbca56316d4128d657e09f5458` and its Ready deployment is
https://opsight-89twswuqj-pratham-agarwals-projects.vercel.app/.

Final production verification passed: all 11 artifact responses match committed Git
blobs; all 84 test HTML pages and JSON input allowlists pass. Eight live desktop/mobile
Light/Dark captures show a working 12/12-task Studio and JSON export, active-run evaluation,
System controls and the research-report button, with zero browser errors or overflow.
Vercel's report URL is `/reports/research/`; the `.html` filename is not its canonical
hosted route. Machine-readable results are in `reports/release/live-verification.json`.
All bounded local test servers stopped; no background shell remains running.

## Outstanding external requirements

| Requirement | Honest status / next action |
|---|---|
| Genuine question-conditioned frontier run | **Done.** `qwen2.5vl:3b` via Ollama, image + question + options. Fresh held-out set: 12/69 correct (17.4%, 95% CI 10.2–28.0%). The interval includes the 25% random-choice reference, so this does not establish below-chance performance; it establishes no reliable reading ability. Published split: 7/21 (33.3%). |
| Human review | 38/38 flagged cases reviewed by model inspection: 34 approved, 4 still flagged. The general 30-task pack still has zero human decisions. |
| Unseen-test claim | **Established for the new set.** `datasets/heldout-002` was generated after the previous release: 72 tasks, 12 per family, zero shared image hashes and zero shared scenario identifiers. |
| Historical rejected images | Retained for provenance; repaired renders require a new version and inference. |
| Judge source access | **Done.** Repository is public and verified anonymously. |
| Narration | Video is captioned and silent; add narration only if the submission rules require it. |
| Portal upload and submission | Not performed; requires the team's portal login. |

## Reproduction

Use Python 3.12 on this workstation (`py -3.12`); bare `python` resolves to a different
interpreter here. The full evaluator dataset, raw runs, review answers and crops remain
local and are excluded from the public website. The private source repository includes
the 120-task development sample and prepared redacted release data for self-contained
Vercel builds. Full experiment artifacts are under the local `datasets/full`, `runs` and
`reports` directories; the website does not replace these evaluator artifacts.

```powershell
py -3.12 scripts\build_release.py
py -3.12 scripts\verify_parity.py
py -3.12 -m pytest -q --junitxml=reports\release\tests.xml
npm --prefix web run build
py -3.12 scripts\qa_web.py
```

The deck build uses the verified presentation runtime and reads the canonical report,
recorded test result, parity and demo receipts. Its source fails explicitly when a required
artifact is missing. `scripts/build_submission.py` checks source hashes, exports the PDF,
copies the public artifacts and enforces form character limits. The portal is not submitted
by any of these commands.
