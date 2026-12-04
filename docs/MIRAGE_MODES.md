# Verified Mirage experiment boundaries

Installed runtime: `cactus-compute 4.3.1`. The adapter reports the following
three independent interfaces; none receives a natural-language question.

| Mode | Input | Experiment | Executed predictions |
|---|---|---|---:|
| decision | PNG + enum options | option discrimination | 309 |
| OCR | PNG, text section | OCR-based option matching | 309 |
| structured perception | PNG, structured sections | perception | 0 |

The saved SDK probe in `scripts/probe_mirage.py` and capability provenance
record that passing `question=` or `prompt=` did not change output. The
installed runtime and each adapter mode were checked again on 4 December 2026.
Perception capabilities are interface support, not a measured accuracy result.

After fixing the scorer's abstention conversion, decision-form results are
29 correct, 59 incorrect and 221 explicit abstentions. OCR results are
9 correct, 16 incorrect and 284 explicit abstentions. No inference was
repeated and no raw response was changed. The immutable source run and the
per-record correction log remain evaluator-only.

Decision accuracy is 29/88; coverage 88/309; exact match 29/309. OCR accuracy
is 9/25; coverage 25/309; exact match 9/309. Latency populations contain all
309 recorded attempts per mode. Public comparisons exclude this cross-mode
pair: it cannot support a model ranking or a reasoning-performance claim.
