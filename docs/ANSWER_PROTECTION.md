# Answer protection

The static Vercel application serves an allowlisted model input at
`/inputs/tasks/<task-id>.json`: identifier, image URL, question, four options,
family and split. Test records in the prepared dataset contain no answer,
oracle trace, evidence mapping, measured difficulty margin or seed. Test
scenario metadata and confusion matrices are excluded as well. This boundary
is checked even when Vercel uses committed data without the source dataset.

Public development/validation examples retain answers and evidence for judges.
Studio generates separate public examples; it has no access to the private
evaluation artifacts. Provider keys are read only by the Python adapters.

References remain in evaluator-controlled `datasets/full`, outside the Vercel
`web` root and ignored by Git. Runs, review packs and complete reports also
remain local. Do not copy them into public assets or include them in a source
release. For genuinely new evaluations use a new private dataset and keep its
seeds and full artifacts in evaluator-controlled storage.

The evaluator records an immutable received prediction before reading its
reference:

```powershell
py -3.12 scripts\score_protected.py --dataset datasets\full --submission predictions.jsonl --output runs\submission-001
```

Reusing an output directory fails rather than replacing a submission. The
scored report is evaluator-only; any published predictions must exclude
test-item references, correctness labels and reference-dependent raw outputs.

## Historical disclosure

The original 309-task release, including its 84 test tasks, previously exposed
references in task pages and JavaScript. Their removal prevents new downloads
from this release; it **cannot undo prior disclosure or prove the split is
unseen**. Existing results are disclosed-data baselines. A fresh private test
set is required before claiming an uncontaminated held-out result. The public
repository also preserves original demonstration data and historical commits.
