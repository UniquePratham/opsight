"""Probe whether Mirage accepts a question, and what its output shapes are.

This is the evidence behind the capability declaration. It runs the real model, so it is
slow (~12 s init) but it is the only way to make a defensible claim.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

os.environ.setdefault("CACTUS_TELEMETRY", "0")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import cactus

ROOT = Path(__file__).resolve().parents[1]
IMAGE = ROOT / "datasets" / "demo" / "scenarios" / "OPS-0001" / "image.png"

print("image exists:", IMAGE.exists())
started = time.perf_counter()
model = cactus.Mirage()
print(f"init: {time.perf_counter() - started:.1f}s")

# 1. Baseline describe, to see the real output shape.
t = time.perf_counter()
base = model.describe(str(IMAGE), sections=["text"])
print(f"describe(text): {time.perf_counter() - t:.2f}s")
print("  top-level keys:", sorted(base.keys()))
text_items = base.get("text", [])
print("  text items:", len(text_items))
if text_items:
    print("  first item:", json.dumps(text_items[0], ensure_ascii=False)[:200])

# 2. Does a question-like setting change anything? Pass it as a setting and compare.
question = "Which equipment identifier shows the highest vibration reading?"
t = time.perf_counter()
with_q = model.describe(str(IMAGE), sections=["text"], question=question)
print(f"describe(text, question=...): {time.perf_counter() - t:.2f}s")
print("  identical to baseline:", with_q == base)

# 3. Does a prompt-like setting change anything?
t = time.perf_counter()
with_prompt = model.describe(str(IMAGE), sections=["text"], prompt=question)
print(f"describe(text, prompt=...): {time.perf_counter() - t:.2f}s")
print("  identical to baseline:", with_prompt == base)

# 4. The documented decision form.
options = ["P-204", "M-118", "V-330", "C-402"]
t = time.perf_counter()
decision = model.extract(str(IMAGE), {"answer": {"enum": options}})
print(f"extract(enum): {time.perf_counter() - t:.2f}s")
print("  result:", json.dumps(decision, ensure_ascii=False)[:400])

# 5. A free-text field, to see whether it can answer a question at all.
# The form syntax is `{"field": {"text": {...}}}`; `{"type": "text"}` is rejected.
for form in ({"answer": {"text": {}}}, {"answer": {"text": {"max_length": 40}}}):
    try:
        t = time.perf_counter()
        free = model.extract(str(IMAGE), form)
        print(f"extract({list(form['answer'])[0]}): {time.perf_counter() - t:.2f}s")
        print("  result:", json.dumps(free, ensure_ascii=False)[:400])
        break
    except Exception as exc:
        print(f"extract({form}) failed: {exc}")

# 6. Does the decision form change when the question is supplied as a setting?
# If it does not, the form cannot be conditioned on the question.
t = time.perf_counter()
decision_q = model.extract(
    str(IMAGE), {"answer": {"enum": options}}, question=question
)
print(f"extract(enum, question=...): {time.perf_counter() - t:.2f}s")
print("  identical to plain extract:", decision_q == decision)
