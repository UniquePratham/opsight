"""Distractor generation.

Distractors must be *plausible*: drawn from the same value space as the correct answer, so
a model cannot eliminate them on format alone.  Every distractor is checked against the
scenario to guarantee it is not accidentally also correct.
"""

from __future__ import annotations

from ..schemas import Metric, ScenarioView
from ..generator.seed import SeedStream


def equipment_distractors(
    view: ScenarioView, stream: SeedStream, correct: str, count: int = 3
) -> list[str]:
    """Other equipment identifiers, preferring ones that share a prefix or digits."""
    correct_item = view.by_id(correct)
    others = [e for e in view.equipment if e.id != correct]
    if len(others) < count:
        raise ValueError(f"not enough equipment to build {count} distractors")

    def similarity(item_id: str) -> tuple[int, int]:
        shared_prefix = 1 if item_id.split("-")[0] == correct_item.id.split("-")[0] else 0
        shared_digits = len(set(item_id.split("-")[-1]) & set(correct_item.id.split("-")[-1]))
        return (shared_prefix, shared_digits)

    ranked = sorted(others, key=lambda e: similarity(e.id), reverse=True)
    # Take the most confusable half, then sample so the option set varies between tasks.
    pool = ranked[: max(count, len(ranked) // 2 + count)]
    return [e.id for e in stream.sample(pool, count)]


def numeric_distractors(
    view: ScenarioView,
    stream: SeedStream,
    metric: Metric,
    correct: float,
    count: int = 3,
    decimals: int = 1,
) -> list[str]:
    """Values near the correct one, plus real readings from other equipment.

    Mixing near-misses with genuine readings is what makes a numeric question hard: a
    distractor that is another machine's real value cannot be rejected by plausibility.
    """
    threshold = view.thresholds[metric]
    candidates: set[float] = set()

    for other in view.equipment:
        value = other.readings[metric]
        if abs(value - correct) > 1e-9:
            candidates.add(round(value, decimals))

    for delta in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0):
        for sign in (1, -1):
            value = round(correct + sign * delta, decimals)
            if value > 0 and abs(value - correct) > 1e-9:
                candidates.add(value)

    for boundary in (threshold.warning, threshold.critical):
        value = round(boundary, decimals)
        if abs(value - correct) > 1e-9:
            candidates.add(value)

    pool = sorted(candidates)
    if len(pool) < count:
        raise ValueError(f"not enough numeric distractors for {metric.value}")

    # Prefer values close to the correct answer, then sample for variety.
    pool.sort(key=lambda v: abs(v - correct))
    near = pool[: max(count * 3, count)]
    chosen = stream.sample(near, count)
    return [f"{v:.{decimals}f}" for v in chosen]


def text_distractors(view: ScenarioView, stream: SeedStream, correct: str, count: int = 3) -> list[str]:
    """Other real strings from the same field, so every option is a genuine dashboard value."""
    pool = [e.id for e in view.equipment if e.id != correct]
    if len(pool) < count:
        raise ValueError("not enough text distractors")
    return stream.sample(pool, count)


def ensure_unique(correct: str, distractors: list[str]) -> list[str]:
    """Reject a distractor set that collides with the answer or repeats itself."""
    seen = {correct}
    unique: list[str] = []
    for item in distractors:
        if item in seen:
            continue
        seen.add(item)
        unique.append(item)
    return unique
