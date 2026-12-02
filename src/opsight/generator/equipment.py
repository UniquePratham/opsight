"""Equipment catalogue and identity generation.

Identifiers are drawn per scenario, so no machine ID is permanently bound to a type or a
condition.  The catalogue only fixes the *vocabulary* (which prefixes and type names are
plausible together), never the assignment.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..generator.seed import SeedStream


@dataclass(frozen=True)
class EquipmentType:
    prefix: str
    name: str
    # Plausible operating envelope per metric: (normal_mean, normal_sigma, spread)
    temperature: tuple[float, float]
    pressure: tuple[float, float]
    vibration: tuple[float, float]
    current: tuple[float, float]
    power: tuple[float, float]


CATALOGUE: tuple[EquipmentType, ...] = (
    EquipmentType("P", "Hydraulic Pump", (62.0, 9.0), (7.4, 1.1), (2.6, 0.9), (38.0, 6.0), (21.0, 4.0)),
    EquipmentType("M", "Main Motor", (70.0, 8.0), (4.9, 0.8), (2.2, 0.7), (52.0, 8.0), (34.0, 6.0)),
    EquipmentType("C", "Cooling Unit", (38.0, 6.0), (5.6, 0.9), (1.8, 0.5), (24.0, 4.0), (15.0, 3.0)),
    EquipmentType("V", "Compressor", (78.0, 10.0), (9.1, 1.4), (3.4, 1.0), (44.0, 7.0), (28.0, 5.0)),
    EquipmentType("B", "Conveyor Belt", (44.0, 7.0), (3.2, 0.6), (2.9, 0.8), (18.0, 3.0), (9.0, 2.0)),
    EquipmentType("F", "Centrifugal Fan", (56.0, 8.0), (2.8, 0.5), (3.1, 0.9), (29.0, 5.0), (17.0, 3.0)),
    EquipmentType("H", "Heat Exchanger", (84.0, 11.0), (6.8, 1.0), (1.6, 0.4), (21.0, 4.0), (12.0, 2.0)),
    EquipmentType("T", "Storage Tank", (33.0, 5.0), (8.4, 1.2), (0.9, 0.3), (12.0, 2.0), (6.0, 1.0)),
)

LINES: tuple[str, ...] = ("Line A", "Line B", "Line C", "Line D")

FACILITIES: tuple[str, ...] = (
    "North Production Facility",
    "Riverside Processing Plant",
    "Eastgate Manufacturing Works",
    "Harbour Point Refinery",
    "Summit Industrial Complex",
    "Delta Fabrication Site",
)

AREAS: tuple[str, ...] = (
    "Assembly Hall",
    "Compression Bay",
    "Thermal Processing",
    "Packaging Line",
    "Utilities Block",
    "Finishing Cell",
)


def generate_identities(stream: SeedStream, count: int) -> list[tuple[str, EquipmentType]]:
    """Produce ``count`` unique, plausible (id, type) pairs.

    Identifiers deliberately collide in their numeric part (P-204 vs P-240) so OCR and
    association questions have real distractors rather than trivially distinct labels.
    """
    types = stream.sample(CATALOGUE, min(count, len(CATALOGUE)))
    while len(types) < count:
        types.append(stream.choice(CATALOGUE))

    used: set[str] = set()
    identities: list[tuple[str, EquipmentType]] = []
    for equipment_type in types:
        for _ in range(200):
            number = stream.randint(101, 499)
            candidate = f"{equipment_type.prefix}-{number}"
            if candidate in used:
                continue
            # Reject near-duplicates that differ only by a transposition of digits.
            if any(_is_transposition(candidate, other) for other in used):
                continue
            used.add(candidate)
            identities.append((candidate, equipment_type))
            break
        else:  # pragma: no cover - only reachable with an absurd equipment count
            raise RuntimeError("could not allocate a unique equipment identifier")
    return identities


def _is_transposition(a: str, b: str) -> bool:
    if len(a) != len(b) or a == b:
        return False
    diffs = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if len(diffs) != 2:
        return False
    i, j = diffs
    return a[i] == b[j] and a[j] == b[i]
