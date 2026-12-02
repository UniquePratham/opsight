"""Deterministic seeded random number generation.

Every random decision in the pipeline flows through a ``SeedStream`` derived from the
scenario seed and a *named* purpose.  Naming the purpose means adding a new consumer
later cannot shift the numbers an existing consumer sees, which is what keeps old
datasets reproducible after a code change.
"""

from __future__ import annotations

import hashlib
import random
from typing import Iterable, Sequence, TypeVar

T = TypeVar("T")


def derive_seed(seed: int, purpose: str) -> int:
    digest = hashlib.sha256(f"{seed}:{purpose}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


class SeedStream:
    """A named, reproducible random stream."""

    __slots__ = ("seed", "purpose", "_rng")

    def __init__(self, seed: int, purpose: str) -> None:
        self.seed = seed
        self.purpose = purpose
        self._rng = random.Random(derive_seed(seed, purpose))

    # -- primitives ---------------------------------------------------------------
    def random(self) -> float:
        return self._rng.random()

    def uniform(self, low: float, high: float) -> float:
        return self._rng.uniform(low, high)

    def randint(self, low: int, high: int) -> int:
        return self._rng.randint(low, high)

    def choice(self, items: Sequence[T]) -> T:
        return self._rng.choice(list(items))

    def sample(self, items: Sequence[T], k: int) -> list[T]:
        return self._rng.sample(list(items), k)

    def shuffle(self, items: list[T]) -> list[T]:
        self._rng.shuffle(items)
        return items

    def weighted(self, items: Sequence[T], weights: Sequence[float]) -> T:
        return self._rng.choices(list(items), weights=list(weights), k=1)[0]

    def chance(self, probability: float) -> bool:
        return self._rng.random() < probability

    def gauss(self, mu: float, sigma: float) -> float:
        return self._rng.gauss(mu, sigma)

    def fork(self, purpose: str) -> "SeedStream":
        return SeedStream(self.seed, f"{self.purpose}/{purpose}")

    def subset(self, items: Iterable[T], k: int) -> list[T]:
        pool = list(items)
        return self._rng.sample(pool, min(k, len(pool)))
