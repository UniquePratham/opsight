# OpsSight — unslop chart

Standing context for the `unslop-anything` skill. Read before any review or treatment.

## Product

OpsSight is a benchmark factory for visual reasoning over industrial dashboards. It
generates synthetic plant dashboards, derives questions, computes reference answers with a
deterministic oracle, and checks whether each answer is recoverable from the rendered page.

## Platforms and stack

- Web only. Next.js 16 static export, React 19, TypeScript, Recharts 3, plain CSS with
  semantic tokens in `web/src/app/globals.css`.
- Deployed to Vercel at `opsight-benchmark.vercel.app`.

## Kind of page

Two scopes, reviewed separately:

- **The site** (`/`) persuades a judge that the benchmark is real and honest.
- **The app** (`/studio`, `/tasks`, `/scenarios`, `/evaluation`, `/validation`) is where
  someone inspects the dataset and runs the pipeline.

## Top tasks

1. **Judge the benchmark's credibility** — read the snapshot, the validation result and the
   model evaluation, and see the limitations stated plainly.
2. **Inspect a task** — find a task, read its question, see the dashboard and the evidence.
3. **Run the pipeline** — generate, validate and export in the Studio.

## Brand decisions

- Technical editorial: one measured grid, hairline rules instead of boxes, tabular numerals,
  one accent, a sequential ramp for ordered categories.
- Two fully designed themes (light warm paper, dark graphite) over one token set.
- Type: Inter for prose, JetBrains Mono for identifiers and numbers.
- Mark: viewfinder brackets around an aperture — the product reads a rendered frame and
  checks what is visible inside it. Inline SVG, `currentColor`, 20px.

## Accepted exceptions

- **`status-dot`** (`.badge__dot`): always rendered beside a text label inside a badge, so
  the dot is a redundant status cue, never the only signal. Kept.
- **`tracked-caps-label`** on `thead th` (two rules): uppercase table headers are a
  conventional data-table affordance, not an eyebrow above a section. Kept.
- **`tracked-caps-label`** was removed everywhere else: page eyebrows, stat labels, field
  labels, chart captions and Studio labels are now sentence case in the body face.

## Off limits

- The palette, type scale and section structure are deliberate; do not restyle them.
- Do not add a dependency for a visual change.
- Do not invent metrics, testimonials or customer counts. Every figure on the site is read
  from the release artifacts at build time.

## Visits

On.
