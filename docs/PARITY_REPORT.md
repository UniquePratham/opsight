# Python / TypeScript parity report

Executed: `py -3.12 scripts\verify_parity.py`, 4 December 2026.

| Contract | Observed result |
|---|---|
| Materialized Python scenarios | 136 |
| Questions, options and evidence geometry supplied to both implementations | 309 tasks |
| Independently recomputed TypeScript canonical answers | 309/309 match |
| DOM-validation verdicts on the same painted manifests | 309/309 match |
| Templates represented in this dataset | 16 of 19 |
| Repeating the same Studio seed/configuration | identical Studio scenario |
| Seed-identical Python versus Studio generation | **not equivalent** |
| Python versus Studio rendered geometry | **not equivalent** |

The first real cross-runtime run found 35 validation mismatches: uppercase
painted line labels and equipment-centric hero fields. It also exposed a
circular TypeScript path that copied alarms, maintenance and production
directly from the source scenario. These now come from painted elements;
all 309 materialized tasks pass the answer/verdict comparison.

Python is the canonical released dataset. Its PRNG is CPython Mersenne Twister
with SHA-256-derived streams; Studio uses xmur3/mulberry32. Their templates
therefore select different questions, distractors and option orders for a
numeric seed. Their independent renderers intentionally have different
geometry. This release does **not** claim seeded generator, template-selection,
distractor-order or bounding-box equality. Materializing the same scenario
tests oracle semantics, not generator identity. A full seeded parity guarantee
remains unimplemented; replacing the Python generator would invalidate the
archived dataset and measurements and was not done silently.

The comparison helper now treats option reordering, changed evidence and
missing validation records as mismatches. It no longer sorts options or
intersects away absent verdicts, both of which hid meaningful divergence.
