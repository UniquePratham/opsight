# Unslop visit — 2026-12-04 15:05 — Tasks list, header, homepage

Command: `treat` (light case). Scope: `/tasks/` (core task), header mark, homepage.

## Before

| Area | Score | Note |
|---|---|---|
| Task path | 3 | The list is the core task and it works, but the question is visually subordinate to four badges per row. |
| Truthfulness | 4 | Every figure is read from the release. One real defect found and fixed outside this pass: rejected tasks were still in the scoring denominator. |
| Looks generated | 3 | 12 tracked-caps labels above every page, stat, field and chart caption. |
| Web floor | 4 | Real links and buttons, visible focus, zoom allowed, alt text, reduced motion, no horizontal scroll at 375. |

Detector: 13 findings — 12 `tracked-caps-label`, 1 `status-dot`.

## Findings

1. **Badge soup on the task list** (Noticeable). Four badges per row: difficulty,
   cross-panel, split, and "reference withheld". The last repeats on all 84 test rows, and
   "test" repeats on every test row. The question — the thing a reader scans for — was set
   at 12.5px under a row of colored labels.
2. **Tracked-caps labels everywhere** (Minor). `.eyebrow`, `.strip__label`, `.field__label`,
   `.axis-label`, `.studio__field label`, `.studio__stat-label`, `.brand__tag`, and three
   Studio headings.
3. **Header mark** (Minor). A 4-square grid that read as a generic app icon.

## Treatment

- Task row: question first at 13px, one quiet metadata line beneath it (id / family /
  difficulty / cross-panel / status), layout column kept. Badges removed from the row.
  Rejected rows are the only colored status.
- Labels: sentence case in the body face at 11px, no letter spacing. Table headers kept.
- Mark: viewfinder brackets around an aperture, inline SVG in `currentColor`.

## After

Detector: 3 findings — 2 table headers (waived), 1 status dot (waived, always beside text).

- Containers: unchanged (the design already avoids cards).
- Colors: unchanged; the only new color use is `--critical` on a rejected row, which is a
  real status.
- Task: the question is now the first thing read, and the row is one Tab target as before.

## Not checked

- Performance not profiled.
- No fresh-context sub-agent was available; the after was reviewed by re-reading the
  rendered screenshots at 1440 and 390 in both themes.
- 200% zoom not exercised in this pass; the layout is unchanged in structure.
