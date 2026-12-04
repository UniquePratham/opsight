# Executed screenshot and geometry audit

All 136 archived scenarios were repainted, covering 309 tasks. The raw audit
is evaluator-only in `reports/render-audit/render-audit.json`; actual crops
are saved by the release builder. Six checks now have a single registry,
implementation, version, test, timestamp and per-task result.

The fresh audit found **five tasks with covered equipment readings**:
`OPS-0010-T03`, `OPS-0048-T03`, `OPS-0057-T03`, `OPS-0070-T01` and
`OPS-0079-T03`. The 720p grid allowed its equipment panel to shrink while
its contents overlapped the threshold panel. The renderer now sizes rows
to their content and uses compact equipment/thresholds at 720p. Regression
checks cover 4, 6 and 7 machines, plus an actual full-page covering overlay.
The factory rejects covered evidence rather than producing a valid task.

**Historical images and inference results have not been rewritten.** The
published validation rejects those five historical tasks, instead of claiming
309/309 valid. Four PNG crops also need review. A failure to open a PNG is an
error, not an implicit approval.

Only **275/309** task images were byte-identical when repainted with the
pre-repair renderer. The other **34** use the previously corrected vibration
bar: archived images plot the oldest reading, while current code plots the
latest. Existing predictions remain tied to their archived image hashes.
Those tasks are flagged for reproducibility review; fresh renders must be
versioned and reevaluated, never substituted under an old result.

The checks establish bounds, minimum region size, non-flat image content,
contrast, edge risks, sampled hit-test occlusion and ancestor clipping.
They **do not prove semantic text recovery**. No independent OCR engine is
installed here, and no human approvals exist. Raster and DOM checks are
complementary evidence, not a claim of complete human legibility.
