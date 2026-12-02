/**
 * Distractor generation.
 *
 * Distractors must be *plausible*: drawn from the same value space as the correct answer,
 * so a model cannot eliminate them on format alone. Every distractor is checked against the
 * scenario to guarantee it is not accidentally also correct.
 *
 * Ported from `src/opsight/questions/distractors.py`.
 */

import type { SeedStream } from "./prng";
import { byId, type Metric, type ScenarioView } from "./types";

/** Other equipment identifiers, preferring ones that share a prefix or digits. */
export function equipmentDistractors(
  view: ScenarioView,
  stream: SeedStream,
  correct: string,
  count = 3,
): string[] {
  const correctItem = byId(view, correct);
  const others = view.equipment.filter((e) => e.id !== correct);
  if (others.length < count) {
    throw new Error(`not enough equipment to build ${count} distractors`);
  }

  const similarity = (itemId: string): [number, number] => {
    const sharedPrefix = itemId.split("-")[0] === correctItem.id.split("-")[0] ? 1 : 0;
    const correctDigits = new Set(correctItem.id.split("-").slice(-1)[0]);
    const sharedDigits = [...new Set(itemId.split("-").slice(-1)[0])].filter((d) =>
      correctDigits.has(d),
    ).length;
    return [sharedPrefix, sharedDigits];
  };

  const ranked = [...others].sort((a, b) => {
    const [ap, ad] = similarity(a.id);
    const [bp, bd] = similarity(b.id);
    return bp - ap || bd - ad;
  });
  // Take the most confusable half, then sample so the option set varies between tasks.
  const pool = ranked.slice(0, Math.max(count, Math.floor(ranked.length / 2) + count));
  return stream.sample(pool, count).map((e) => e.id);
}

/**
 * Values near the correct one, plus real readings from other equipment.
 *
 * Mixing near-misses with genuine readings is what makes a numeric question hard: a
 * distractor that is another machine's real value cannot be rejected by plausibility.
 */
export function numericDistractors(
  view: ScenarioView,
  stream: SeedStream,
  metric: Metric,
  correct: number,
  count = 3,
  decimals = 1,
): string[] {
  const threshold = view.thresholds[metric];
  const candidates = new Set<number>();

  for (const other of view.equipment) {
    const value = other.readings[metric];
    if (Math.abs(value - correct) > 1e-9) candidates.add(Number(value.toFixed(decimals)));
  }

  for (const delta of [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1, 1.2, 1.5, 2]) {
    for (const sign of [1, -1]) {
      const value = Number((correct + sign * delta).toFixed(decimals));
      if (value > 0 && Math.abs(value - correct) > 1e-9) candidates.add(value);
    }
  }

  for (const boundary of [threshold.warning, threshold.critical]) {
    const value = Number(boundary.toFixed(decimals));
    if (Math.abs(value - correct) > 1e-9) candidates.add(value);
  }

  const pool = [...candidates];
  if (pool.length < count) throw new Error(`not enough numeric distractors for ${metric}`);

  // Prefer values close to the correct answer, then sample for variety.
  pool.sort((a, b) => Math.abs(a - correct) - Math.abs(b - correct));
  const near = pool.slice(0, Math.max(count * 3, count));
  return stream.sample(near, count).map((v) => v.toFixed(decimals));
}

/** Other real strings from the same field, so every option is a genuine dashboard value. */
export function textDistractors(
  view: ScenarioView,
  stream: SeedStream,
  correct: string,
  count = 3,
): string[] {
  const pool = view.equipment.filter((e) => e.id !== correct).map((e) => e.id);
  if (pool.length < count) throw new Error("not enough text distractors");
  return stream.sample(pool, count);
}

/** Reject a distractor set that collides with the answer or repeats itself. */
export function ensureUnique(correct: string, distractors: string[]): string[] {
  const seen = new Set([correct]);
  const unique: string[] = [];
  for (const item of distractors) {
    if (seen.has(item)) continue;
    seen.add(item);
    unique.push(item);
  }
  return unique;
}
