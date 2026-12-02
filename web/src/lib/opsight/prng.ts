/**
 * Deterministic seeded random streams.
 *
 * Every random decision flows through a `SeedStream` derived from the scenario seed and a
 * *named* purpose. Naming the purpose means adding a new consumer later cannot shift the
 * numbers an existing consumer sees, which is what keeps old datasets reproducible after
 * a code change.
 *
 * The PRNG is xmur3 (string hash) + mulberry32 (32-bit generator). Both are small,
 * well-known and fully deterministic, so the same seed produces the same scenario in any
 * browser on any platform. This is a deliberate departure from Python's Mersenne Twister:
 * matching CPython's stream bit-for-bit is not required, and a documented algorithm that
 * is identical everywhere is a stronger guarantee than an accidental one.
 */

/** xmur3: hash a string into a 32-bit seed. */
function xmur3(str: string): () => number {
  let h = 1779033703 ^ str.length;
  for (let i = 0; i < str.length; i += 1) {
    h = Math.imul(h ^ str.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  return () => {
    h = Math.imul(h ^ (h >>> 16), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    h ^= h >>> 16;
    return h >>> 0;
  };
}

/** mulberry32: a fast, high-quality 32-bit PRNG returning floats in [0, 1). */
function mulberry32(a: number): () => number {
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export class SeedStream {
  readonly seed: number;
  readonly purpose: string;
  private readonly next: () => number;

  constructor(seed: number, purpose: string) {
    this.seed = seed;
    this.purpose = purpose;
    const hash = xmur3(`${seed}:${purpose}`);
    this.next = mulberry32(hash());
  }

  // -- primitives ------------------------------------------------------------
  random(): number {
    return this.next();
  }

  uniform(low: number, high: number): number {
    return low + this.next() * (high - low);
  }

  /** Inclusive on both ends, matching Python's `randint`. */
  randint(low: number, high: number): number {
    return low + Math.floor(this.next() * (high - low + 1));
  }

  choice<T>(items: readonly T[]): T {
    if (items.length === 0) throw new Error("choice from an empty list");
    return items[Math.floor(this.next() * items.length)];
  }

  sample<T>(items: readonly T[], k: number): T[] {
    const pool = [...items];
    const take = Math.min(k, pool.length);
    // Fisher-Yates partial shuffle: deterministic and unbiased.
    for (let i = 0; i < take; i += 1) {
      const j = i + Math.floor(this.next() * (pool.length - i));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    return pool.slice(0, take);
  }

  shuffle<T>(items: T[]): T[] {
    for (let i = items.length - 1; i > 0; i -= 1) {
      const j = Math.floor(this.next() * (i + 1));
      [items[i], items[j]] = [items[j], items[i]];
    }
    return items;
  }

  weighted<T>(items: readonly T[], weights: readonly number[]): T {
    const total = weights.reduce((sum, w) => sum + w, 0);
    let roll = this.next() * total;
    for (let i = 0; i < items.length; i += 1) {
      roll -= weights[i];
      if (roll <= 0) return items[i];
    }
    return items[items.length - 1];
  }

  chance(probability: number): boolean {
    return this.next() < probability;
  }

  /** Box-Muller, so a normal draw is available without a library. */
  gauss(mu: number, sigma: number): number {
    const u = Math.max(this.next(), Number.EPSILON);
    const v = this.next();
    return mu + sigma * Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  }

  fork(purpose: string): SeedStream {
    return new SeedStream(this.seed, `${this.purpose}/${purpose}`);
  }
}
