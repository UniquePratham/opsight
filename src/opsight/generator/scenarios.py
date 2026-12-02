"""Scenario generation: the single source of truth for every downstream artefact.

The generator is a pure function of ``(seed, scenario_id, config)``.  It never renders,
never asks a question and never computes an answer; those are separate stages that read
the scenario it produces.
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass

from ..schemas import (
    GENERATOR_VERSION,
    Alarm,
    Anomaly,
    Complexity,
    Equipment,
    Layout,
    MaintenanceNote,
    Metric,
    ProductionLine,
    Resolution,
    Scenario,
    Status,
    Theme,
)
from .alarms import generate_alarms, generate_maintenance, inject_anomaly
from .equipment import AREAS, FACILITIES, LINES, generate_identities
from .sensors import generate_history, generate_rate_series, generate_readings, generate_thresholds
from .seed import SeedStream

# Which metric each family of question is most naturally asked about.
PRIMARY_METRIC: dict[str, Metric] = {
    "temperature": Metric.TEMPERATURE,
    "pressure": Metric.PRESSURE,
    "vibration": Metric.VIBRATION,
}

EQUIPMENT_COUNT_BY_COMPLEXITY: dict[Complexity, tuple[int, int]] = {
    Complexity.SIMPLE: (4, 4),
    Complexity.MODERATE: (5, 6),
    Complexity.DENSE: (6, 7),
}


@dataclass(frozen=True)
class GenerationRequest:
    scenario_id: str
    seed: int
    layout: Layout
    theme: Theme
    complexity: Complexity
    resolution: Resolution
    equipment_count: int | None = None
    inject_anomaly: bool = False
    history_points: int = 12


def _timestamp(stream: SeedStream) -> str:
    base = _dt.datetime(2026, 11, 24, 6, 0, 0)
    offset = _dt.timedelta(minutes=stream.randint(0, 60 * 14))
    return (base + offset).strftime("%Y-%m-%d %H:%M:%S")


def generate_scenario(request: GenerationRequest) -> Scenario:
    stream = SeedStream(request.seed, f"scenario:{request.scenario_id}")

    low, high = EQUIPMENT_COUNT_BY_COMPLEXITY[request.complexity]
    count = request.equipment_count or stream.randint(low, high)
    count = max(4, min(count, 7))

    thresholds = generate_thresholds(stream.fork("thresholds"))
    identities = generate_identities(stream.fork("identities"), count)

    # Assign each equipment a target band so the dashboard has a controlled mix of states.
    bands: list[str] = []
    for index in range(count):
        if index == 0:
            bands.append("critical")
        elif index == 1:
            bands.append("warning")
        else:
            bands.append(stream.weighted(["normal", "warning", "critical"], [0.72, 0.2, 0.08]))

    equipment: list[Equipment] = []
    for index, ((equipment_id, equipment_type), band) in enumerate(zip(identities, bands)):
        reading_stream = stream.fork(f"readings:{equipment_id}")
        target_metric = reading_stream.choice(list(Metric))
        readings = generate_readings(reading_stream, equipment_type, thresholds, band, target_metric)
        equipment.append(
            Equipment(
                id=equipment_id,
                type=equipment_type.name,
                line=reading_stream.choice(LINES),
                readings=readings,
                status=Status.NORMAL,  # replaced below once thresholds are applied
                schematic_index=index,
            )
        )

    # Derive status from the rounded readings so the label and the numbers always agree.
    derived: list[Equipment] = []
    for item in equipment:
        worst = Status.NORMAL
        for metric, value in item.readings.items():
            status = thresholds[metric].classify(value)
            if status is Status.CRITICAL:
                worst = Status.CRITICAL
                break
            if status is Status.WARNING:
                worst = Status.WARNING
        derived.append(item.model_copy(update={"status": worst}))

    anomalies: list[Anomaly] = []
    if request.inject_anomaly:
        derived, anomalies = inject_anomaly(stream.fork("anomaly"), derived, thresholds, "status_mismatch")

    alarms: list[Alarm] = generate_alarms(stream.fork("alarms"), derived, thresholds)
    maintenance: list[MaintenanceNote] = generate_maintenance(
        stream.fork("maintenance"), derived, count=stream.randint(2, 3)
    )

    history: dict[str, dict[Metric, list[float]]] = {}
    for item in derived:
        history_stream = stream.fork(f"history:{item.id}")
        history[item.id] = {}
        for metric in (Metric.TEMPERATURE, Metric.PRESSURE, Metric.VIBRATION):
            trend = history_stream.weighted(["rising", "falling", "flat"], [0.4, 0.3, 0.3])
            history[item.id][metric] = generate_history(
                history_stream, item.readings, metric, request.history_points, trend
            )

    production: list[ProductionLine] = []
    for line in LINES[: stream.randint(2, 3)]:
        line_stream = stream.fork(f"production:{line}")
        target = round(line_stream.uniform(180.0, 420.0), 1)
        trend = line_stream.weighted(["rising", "falling", "flat"], [0.4, 0.3, 0.3])
        production.append(
            ProductionLine(
                line=line,
                units_produced=line_stream.randint(4_000, 26_000),
                efficiency_pct=round(line_stream.uniform(72.0, 97.0), 1),
                rate_series=generate_rate_series(line_stream, target, request.history_points, trend),
                target_rate=round(target * line_stream.uniform(0.9, 1.15), 1),
            )
        )

    return Scenario(
        scenario_id=request.scenario_id,
        seed=request.seed,
        facility=stream.choice(FACILITIES),
        area=stream.choice(AREAS),
        layout=request.layout,
        theme=request.theme,
        complexity=request.complexity,
        resolution=request.resolution,
        equipment=derived,
        thresholds=thresholds,
        alarms=alarms,
        history=history,
        production=production,
        maintenance=maintenance,
        timestamp=_timestamp(stream.fork("timestamp")),
        anomalies=anomalies,
        generator_version=GENERATOR_VERSION,
    )


def plan_requests(
    count: int,
    seed: int,
    layouts: tuple[str, ...],
    themes: tuple[str, ...],
    complexities: tuple[str, ...],
    resolutions: tuple[tuple[int, int], ...],
    anomaly_rate: float = 0.25,
    history_points: int = 12,
    start_index: int = 1,
) -> list[GenerationRequest]:
    """Deterministically spread ``count`` scenarios across the variation axes.

    The axes are combined into their full cartesian product and walked in a fixed
    shuffled order, so a small dataset still covers every layout, theme, complexity and
    resolution at least once, and no two consecutive scenarios share a layout.
    """
    stream = SeedStream(seed, "plan")
    combos = [
        (layout, theme, complexity, resolution)
        for layout in layouts
        for theme in themes
        for complexity in complexities
        for resolution in resolutions
    ]
    stream.shuffle(combos)

    requests: list[GenerationRequest] = []
    for offset in range(count):
        index = start_index + offset
        layout, theme, complexity, (width, height) = combos[offset % len(combos)]
        requests.append(
            GenerationRequest(
                scenario_id=f"OPS-{index:04d}",
                seed=stream.randint(1, 2**31 - 1),
                layout=Layout(layout),
                theme=Theme(theme),
                complexity=Complexity(complexity),
                resolution=Resolution(width=width, height=height),
                inject_anomaly=stream.chance(anomaly_rate),
                history_points=history_points,
            )
        )
    return requests
