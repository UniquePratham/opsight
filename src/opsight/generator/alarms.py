"""Alarm, maintenance and anomaly generation.

Alarms are derived from the readings and thresholds, so an alarm can never contradict the
numbers on screen.  Anomalies are the one place where a contradiction is *intended*; each
one is recorded explicitly so the validator can tell a designed inconsistency from a
generation defect.
"""

from __future__ import annotations

from ..schemas import (
    METRIC_LABELS,
    Alarm,
    Anomaly,
    Equipment,
    MaintenanceNote,
    Metric,
    MetricThreshold,
    Severity,
    Status,
)
from .seed import SeedStream

ALARM_TEMPLATES: dict[Metric, str] = {
    Metric.TEMPERATURE: "Temperature exceeded {level} threshold",
    Metric.PRESSURE: "Pressure exceeded {level} threshold",
    Metric.VIBRATION: "Vibration exceeded {level} threshold",
    Metric.CURRENT: "Motor current exceeded {level} threshold",
    Metric.POWER: "Power draw exceeded {level} threshold",
}

MAINTENANCE_NOTES: tuple[str, ...] = (
    "Bearing inspection overdue",
    "Lubrication service scheduled",
    "Seal replacement required",
    "Filter cartridge replacement due",
    "Alignment check recommended",
    "Coolant top-up required",
)


def generate_alarms(
    stream: SeedStream,
    equipment: list[Equipment],
    thresholds: dict[Metric, MetricThreshold],
) -> list[Alarm]:
    """One alarm per equipment/metric that is outside its normal band.

    The alarm names the metric that is worst, which is what makes cross-panel questions
    ("which equipment does this alarm refer to, and what is its temperature?") well-posed.
    """
    alarms: list[Alarm] = []
    for item in equipment:
        worst_metric: Metric | None = None
        worst_status = Status.NORMAL
        for metric, value in item.readings.items():
            status = thresholds[metric].classify(value)
            if status is Status.CRITICAL:
                worst_metric, worst_status = metric, Status.CRITICAL
                break
            if status is Status.WARNING and worst_status is Status.NORMAL:
                worst_metric, worst_status = metric, Status.WARNING
        if worst_metric is None:
            continue
        level = "critical" if worst_status is Status.CRITICAL else "warning"
        alarms.append(
            Alarm(
                equipment_id=item.id,
                severity=Severity.CRITICAL if worst_status is Status.CRITICAL else Severity.WARNING,
                message=ALARM_TEMPLATES[worst_metric].format(level=level),
                metric=worst_metric,
            )
        )
    # Deterministic ordering: critical first, then by equipment id.
    alarms.sort(key=lambda a: (a.severity is not Severity.CRITICAL, a.equipment_id))
    return alarms


def generate_maintenance(stream: SeedStream, equipment: list[Equipment], count: int) -> list[MaintenanceNote]:
    """At least two notes, so a cross-panel vibration comparison is not trivial."""
    count = max(2, min(count, len(equipment)))
    chosen = stream.sample(equipment, count)
    notes: list[MaintenanceNote] = []
    for item in chosen:
        notes.append(
            MaintenanceNote(
                equipment_id=item.id,
                note=stream.choice(MAINTENANCE_NOTES),
                due_in_days=stream.randint(1, 21),
                severity=stream.weighted([Severity.INFO, Severity.WARNING], [0.6, 0.4]),
            )
        )
    notes.sort(key=lambda n: n.equipment_id)
    return notes


def inject_anomaly(
    stream: SeedStream,
    equipment: list[Equipment],
    thresholds: dict[Metric, MetricThreshold],
    kind: str,
) -> tuple[list[Equipment], list[Anomaly]]:
    """Introduce exactly one controlled inconsistency and record it.

    ``status_mismatch``
        The status label disagrees with the readings.  The readings stay authoritative for
        every other question, so the anomaly is the *only* thing that changed.
    """
    if kind != "status_mismatch":  # pragma: no cover - reserved for future families
        raise ValueError(f"unsupported anomaly kind {kind}")

    candidates = [e for e in equipment if e.status is not Status.CRITICAL]
    if not candidates:
        return equipment, []
    target = stream.choice(candidates)
    implied = Status.NORMAL
    for metric, value in target.readings.items():
        status = thresholds[metric].classify(value)
        if status is Status.CRITICAL:
            implied = Status.CRITICAL
            break
        if status is Status.WARNING:
            implied = Status.WARNING
    displayed = Status.CRITICAL if implied is not Status.CRITICAL else Status.NORMAL

    updated = [
        e.model_copy(update={"status": displayed, "status_source": "injected"}) if e.id == target.id else e
        for e in equipment
    ]
    anomaly = Anomaly(
        kind="status_mismatch",
        equipment_id=target.id,
        description=(
            f"{target.id} displays status {displayed.value} while its readings imply {implied.value}"
        ),
        displayed=displayed.value,
        implied=implied.value,
    )
    return updated, [anomaly]


def describe_metric(metric: Metric) -> str:
    return METRIC_LABELS[metric]
