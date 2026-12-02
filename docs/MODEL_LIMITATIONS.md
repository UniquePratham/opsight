# Model limitations

This document states what the evaluation results do and do not show. It is written to be read
alongside the report, not instead of it.

## Mirage

### What it is

Mirage is a 51.3M-parameter vision model from Cactus Compute, quantised to about 22 MB. It
runs locally on CPU. On the development machine used for this project, initialisation took
about 12 seconds (including the first weight download) and inference took about 1.4 seconds
per image.

### What its interface actually is

The documented entry points are:

```python
vision.describe(image, sections=..., fields=...)   # structured record, no question
vision.extract(image, form)                        # constrained form fill
```

**Neither accepts a question.** This is the single most important limitation in the results.

### What the decision-form result measures

The `mirage` adapter uses `extract()` with an enum of the four options:

```python
vision.extract(image, {"answer": {"enum": ["P-204", "M-102", "C-301", "V-405"]}})
```

Mirage scores each option against the image and returns the highest-scoring one with a
probability for every candidate. Because the question text is not an input, the model cannot
know *which* property to compare. On a dashboard that shows every machine identifier, it tends
to select the same identifier for every question about that dashboard.

The result therefore measures **option discrimination**, not question-conditioned visual
reasoning. Every prediction records `question_conditioned: false` in its metadata, and the
report states this limitation next to the score.

### What the OCR result measures

The `mirage-ocr` adapter uses `describe(sections=["text"])` and matches the option text against
Mirage's OCR output. It can only succeed when exactly one option appears in the image. On a
dashboard that shows every machine identifier, several options are always present, so
abstention is the honest outcome.

This is a **perception-only experiment**, reported separately and never mixed into the
decision-form score.

### What Mirage's results do not show

- They are not a frontier-model comparison. Mirage is a compact local baseline.
- They do not measure Mirage's OCR accuracy in isolation. The OCR mode measures whether OCR
  output can select an option, which is a different question.
- They do not generalise to Mirage's performance on natural photographs, which is what the
  model was primarily designed for.

## Hosted frontier models

The `openai` and `gemini` adapters implement question-conditioned evaluation: the model
receives the screenshot, the question and the four options, and returns a JSON object with its
chosen answer.

If no credentials are configured, the model is recorded as `skipped` with an explanation. It is
never scored as zero. The report shows an explicit skipped status and the command needed to run
the evaluation.

## Statistical limitations

### Small samples

Accuracy is reported with a Wilson score interval and its sample size. At `n = 39`, a point
estimate of 43.6% has a 95% interval of roughly 29–59%. That interval is wide by construction,
and it is shown rather than hidden.

### Multiple comparisons

The report breaks accuracy down by family, difficulty, layout, resolution, complexity and
cross-panel status. Each of those breakdowns is a separate comparison. With small `n` per cell,
a difference between two cells may be noise. The report shows `n` next to every figure so a
reader can judge.

### No significance claims

The report does not claim that one model is better than another. It reports point estimates
with intervals. A claim of superiority would require a paired test on a larger sample.

## Rendering limitations

### Font dependence

The stylesheet requests Inter, falling back to Segoe UI, Roboto, Helvetica Neue or Arial. A
host without Inter renders different glyph metrics. This changes the pixels but not the
scenario, the question or the reference answer, because no question depends on a glyph's exact
shape.

### Synthetic dashboards

The dashboards are plausible operational interfaces, not real plant data. They are designed to
exercise visual reasoning, not to reproduce any specific SCADA or HMI product.

### Resolution

Three resolutions are supported: 1280x720, 1440x900 and 1600x900. Smaller viewports drop
secondary panels (for example the second chart in the multi-column layout) so the required
panels always fit. The information architecture is unchanged; only the panel count differs.

## Task limitations

### Multiple choice only

The MVP uses four-option multiple choice. The schema supports numeric and free-text answers
(`AnswerType`), but no template currently produces them. A model that can read a value but
cannot select it from four options is not distinguished from one that cannot read it at all.

### Difficulty is declared, not measured

Each template declares a difficulty. That declaration is a design choice, not an empirical
measurement. The report shows accuracy by declared difficulty, which is useful for comparison
but does not validate the labels.

### Anomaly detection is one kind

The MVP injects one kind of inconsistency: a status label that contradicts the readings. The
schema supports alarm mismatches and trend mismatches, but no generator currently produces
them.

## What would strengthen the results

1. A frontier model with credentials, evaluated on the same tasks.
2. A larger dataset, so per-cell intervals narrow.
3. A paired significance test between models on identical tasks.
4. A human baseline: how often does an operator get these right?
5. Numeric-answer templates, so reading a value is measured separately from selecting it.
