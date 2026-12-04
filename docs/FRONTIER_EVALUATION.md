# Frontier evaluation status

**Blocked by credentials; zero raw frontier predictions.**

Executed on 4 December 2026:

```powershell
py -3.12 -m opsight.cli evaluate --dataset datasets\full --split test --models openai,gemini --output runs\frontier-heldout
```

The actual grouped split contains **84** tasks, with at least 12 in each
family. Both adapters recorded `not_run: true`, empty prediction arrays and
explicit credential/model configuration errors. No API request was made.
This is not a frontier result, and no frontier accuracy is reported.

Both request contracts are exercised with intercepted HTTP clients: original
PNG, complete question, four letter-labelled options, provider JSON schema,
local validation, option normalization, refusal/abstention, finite retries,
timeouts, rate limits and provider-error handling. Test doubles establish
request shape and harness behavior; they do not establish model performance.

Configure a supported vision model and its key in the evaluator environment
using `.env.example`, then rerun the command. The existing historical split
was previously public; use a fresh privately generated set before making an
undisclosed held-out claim. Raw responses must remain in private run storage.
