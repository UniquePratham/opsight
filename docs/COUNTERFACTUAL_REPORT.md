# Counterfactual and mutation verification

Executed against the canonical full dataset:

```powershell
py -3.12 scripts\run_counterfactuals.py
py -3.12 scripts\audit_mutations.py
```

- **18/18 answer-changing** and **18/18 answer-invariant** cases succeeded.
- Three distinct scenario examples per family in each direction.
- Zero invalid, failed or exhausted cases in this run.
- Every success retains the exact original question, rechecks its oracle
  preconditions, validates painted evidence and records the mutated scenario,
  image hash, both answers and mutation. Private crops and PNGs are retained.
- Original seven mutations: **7/7 detected**, zero survivors.
- Eight additional targeted breaks: **8/8 detected**, zero survivors.

Targeted breaks cover missing readings, wrong equipment association, changed
threshold, altered chart geometry, hidden warning text, changed spatial
position, screenshot clipping and contradictory visible labels. These eight
are manifest-corruption tests; they are not described as eight independently
rerendered pixel mutations. A separate browser regression renders a covering
overlay and verifies that evidence occlusion is rejected.

The sensitivity experiment is deliberately small and template-aware. It
demonstrates the tested cases, not universal sensitivity over every template.
The original 12-case report is retained in repository history; the active
36-case report supersedes it without rewriting historical inference images.
