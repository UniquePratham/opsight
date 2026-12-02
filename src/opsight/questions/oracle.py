"""Reference-answer calculation.

Every answer is computed by deterministic Python over a ``ScenarioView``.  The same
functions run twice during validation:

1. over the view built from the scenario JSON (the authoritative ground truth), and
2. over the view reconstructed from the rendered DOM (what is actually visible).

If the two disagree, the question depends on something the screenshot does not show, and
the task is rejected.  That is the mechanism that makes "the answer is visible in the
image" a measured property rather than an assumption.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..schemas import METRIC_LABELS, METRIC_UNITS, Metric, ScenarioView, Status


@dataclass(frozen=True)
class Answer:
    value: str
    trace: list[str]


def _fmt(value: float, decimals: int = 1) -> str:
    return f"{value:.{decimals}f}"


# --------------------------------------------------------------------------------------
# Family A: OCR and identification
# --------------------------------------------------------------------------------------
def highest_metric_equipment(view: ScenarioView, metric: Metric) -> Answer:
    ranked = sorted(view.equipment, key=lambda e: e.readings[metric], reverse=True)
    top = ranked[0]
    if len(ranked) > 1:
        margin = top.readings[metric] - ranked[1].readings[metric]
        if margin < 0.2:
            raise ValueError(
                f"top two {metric.value} readings are within {margin:.2f}, so the maximum is ambiguous"
            )
    trace = [
        f"Read {METRIC_LABELS[metric]} for all {len(view.equipment)} equipment items.",
        f"Maximum is {_fmt(top.readings[metric])} {METRIC_UNITS[metric]} on {top.id}.",
    ]
    return Answer(top.id, trace)


def exact_reading(view: ScenarioView, equipment_id: str, metric: Metric) -> Answer:
    item = view.by_id(equipment_id)
    value = item.readings[metric]
    trace = [f"{equipment_id} {METRIC_LABELS[metric]} reads {_fmt(value)} {METRIC_UNITS[metric]}."]
    return Answer(_fmt(value), trace)


def alarm_equipment(view: ScenarioView, severity: str) -> Answer:
    matches = [a for a in view.alarms if a.severity.value == severity]
    if not matches:
        raise ValueError(f"no {severity} alarm in scenario")
    target = matches[0]
    trace = [f"First {severity} alarm names {target.equipment_id}: '{target.message}'."]
    return Answer(target.equipment_id, trace)


# --------------------------------------------------------------------------------------
# Family B: threshold and status reasoning
# --------------------------------------------------------------------------------------
def exceeds_critical(view: ScenarioView, metric: Metric) -> Answer:
    threshold = view.thresholds[metric]
    over = [e for e in view.equipment if e.readings[metric] >= threshold.critical]
    if len(over) != 1:
        raise ValueError(
            f"expected exactly one equipment above the {metric.value} critical threshold, found {len(over)}"
        )
    item = over[0]
    trace = [
        f"Critical {METRIC_LABELS[metric]} threshold is {_fmt(threshold.critical)} {threshold.unit}.",
        f"{item.id} reads {_fmt(item.readings[metric])}, which is at or above the threshold.",
    ]
    return Answer(item.id, trace)


def in_warning_band(view: ScenarioView, metric: Metric) -> Answer:
    threshold = view.thresholds[metric]
    band = [
        e
        for e in view.equipment
        if threshold.warning <= e.readings[metric] < threshold.critical
    ]
    if len(band) != 1:
        raise ValueError(
            f"expected exactly one equipment in the {metric.value} warning band, found {len(band)}"
        )
    item = band[0]
    trace = [
        f"Warning band is {_fmt(threshold.warning)} to below {_fmt(threshold.critical)} {threshold.unit}.",
        f"{item.id} reads {_fmt(item.readings[metric])}, inside that band.",
    ]
    return Answer(item.id, trace)


def status_inconsistent(view: ScenarioView) -> Answer:
    """The equipment whose displayed status disagrees with its own readings."""
    inconsistent = [e for e in view.equipment if view.implied_status(e) is not e.status]
    if len(inconsistent) != 1:
        raise ValueError(f"expected exactly one inconsistent status, found {len(inconsistent)}")
    item = inconsistent[0]
    implied = view.implied_status(item)
    trace = [
        f"{item.id} displays {item.status.value}.",
        f"Its readings imply {implied.value} against the displayed thresholds.",
    ]
    return Answer(item.id, trace)


# --------------------------------------------------------------------------------------
# Family C: chart and trend
# --------------------------------------------------------------------------------------
def largest_trend_change(view: ScenarioView, metric: Metric) -> Answer:
    """The equipment whose charted series rises the most from first to last point."""
    deltas = {
        equipment_id: series[metric][-1] - series[metric][0]
        for equipment_id, series in view.history.items()
        if metric in series and len(series[metric]) >= 2
    }
    if not deltas:
        raise ValueError(f"no charted {metric.value} series with more than one point")
    ranked = sorted(deltas.items(), key=lambda kv: kv[1], reverse=True)
    best_id, best_delta = ranked[0]
    if best_delta <= 0:
        raise ValueError(f"no equipment shows a rising {metric.value} trend")
    if len(ranked) > 1 and best_delta - ranked[1][1] < 0.4:
        raise ValueError(
            f"top two {metric.value} increases differ by only {best_delta - ranked[1][1]:.2f}, "
            "so the largest increase is ambiguous"
        )
    trace = [
        f"Compare first and last plotted point of each {METRIC_LABELS[metric]} series.",
        f"{best_id} rises by {_fmt(best_delta)} {METRIC_UNITS[metric]}, the largest increase.",
    ]
    return Answer(best_id, trace)


def highest_chart_current(view: ScenarioView, metric: Metric) -> Answer:
    """The series whose final plotted value is highest."""
    finals = {
        equipment_id: series[metric][-1]
        for equipment_id, series in view.history.items()
        if metric in series and series[metric]
    }
    if not finals:
        raise ValueError(f"no charted {metric.value} series")
    ranked = sorted(finals.items(), key=lambda kv: kv[1], reverse=True)
    best_id, best_value = ranked[0]
    if len(ranked) > 1 and best_value - ranked[1][1] < 0.2:
        raise ValueError(
            f"top two final {metric.value} values differ by only {best_value - ranked[1][1]:.2f}, "
            "so the highest is ambiguous"
        )
    trace = [
        f"Read the rightmost point of each {METRIC_LABELS[metric]} series.",
        f"{best_id} ends at {_fmt(best_value)} {METRIC_UNITS[metric]}, the highest.",
    ]
    return Answer(best_id, trace)


def decreasing_series(view: ScenarioView, metric: Metric) -> Answer:
    deltas = {
        equipment_id: series[metric][-1] - series[metric][0]
        for equipment_id, series in view.history.items()
        if metric in series and len(series[metric]) >= 2
    }
    falling = [k for k, v in deltas.items() if v < 0]
    if len(falling) != 1:
        raise ValueError(f"expected exactly one falling {metric.value} series, found {len(falling)}")
    best_id = falling[0]
    trace = [
        f"{best_id} falls by {_fmt(abs(deltas[best_id]))} {METRIC_UNITS[metric]} across the chart.",
    ]
    return Answer(best_id, trace)


def production_leader(view: ScenarioView) -> Answer:
    best = max(view.production, key=lambda p: p.units_produced)
    trace = [f"{best.line} produced {best.units_produced:,} units, the highest of {len(view.production)} lines."]
    return Answer(best.line, trace)


# --------------------------------------------------------------------------------------
# Family D: cross-panel relationship
# --------------------------------------------------------------------------------------
def alarm_equipment_temperature(view: ScenarioView, severity: str) -> Answer:
    """Join the alarm panel to the equipment panel: who is alarmed, and what do they read?"""
    matches = [a for a in view.alarms if a.severity.value == severity]
    if not matches:
        raise ValueError(f"no {severity} alarm in scenario")
    target = matches[0]
    item = view.by_id(target.equipment_id)
    trace = [
        f"Alarm panel lists {target.equipment_id} at {severity} severity.",
        f"Equipment panel shows {target.equipment_id} temperature {_fmt(item.readings[Metric.TEMPERATURE])} "
        f"{METRIC_UNITS[Metric.TEMPERATURE]}.",
    ]
    return Answer(_fmt(item.readings[Metric.TEMPERATURE]), trace)


def highest_vibration_with_maintenance(view: ScenarioView) -> Answer:
    """Intersect the equipment panel with the maintenance queue.

    At least two machines must be in the queue, otherwise the answer is simply "the only
    maintained machine" and the vibration comparison — the actual reasoning — is not
    required.  That case is rejected rather than shipped as a trivially answerable task.
    """
    maintained = {note.equipment_id for note in view.maintenance}
    candidates = [e for e in view.equipment if e.id in maintained]
    if len(candidates) < 2:
        raise ValueError(
            f"only {len(candidates)} maintained equipment item(s); the vibration comparison is trivial"
        )
    ranked = sorted(candidates, key=lambda e: e.readings[Metric.VIBRATION], reverse=True)
    best = ranked[0]
    if best.readings[Metric.VIBRATION] - ranked[1].readings[Metric.VIBRATION] < 0.2:
        raise ValueError("the top two maintained vibration readings are too close to be unambiguous")
    trace = [
        f"Maintenance queue names {sorted(maintained)}.",
        f"Of those, {best.id} has the highest vibration at {_fmt(best.readings[Metric.VIBRATION])} "
        f"{METRIC_UNITS[Metric.VIBRATION]}.",
    ]
    return Answer(best.id, trace)


def alarm_line(view: ScenarioView, severity: str) -> Answer:
    """Join the alarm panel to the equipment panel to find the production line."""
    matches = [a for a in view.alarms if a.severity.value == severity]
    if not matches:
        raise ValueError(f"no {severity} alarm in scenario")
    target = matches[0]
    item = view.by_id(target.equipment_id)
    trace = [
        f"{severity} alarm names {target.equipment_id}.",
        f"{target.equipment_id} is assigned to {item.line}.",
    ]
    return Answer(item.line, trace)


# --------------------------------------------------------------------------------------
# Family E: spatial and layout
# --------------------------------------------------------------------------------------
def schematic_neighbour(view: ScenarioView, equipment_id: str, direction: str) -> Answer:
    order = view.schematic_order
    if equipment_id not in order:
        raise ValueError(f"{equipment_id} is not in the schematic")
    index = order.index(equipment_id)
    target_index = index - 1 if direction == "before" else index + 1
    if not 0 <= target_index < len(order):
        raise ValueError(f"{equipment_id} has no neighbour {direction} it in the schematic")
    trace = [
        f"Schematic order is {' -> '.join(order)}.",
        f"{equipment_id} is at position {index + 1}; the node {direction} it is {order[target_index]}.",
    ]
    return Answer(order[target_index], trace)


def schematic_position(view: ScenarioView, position: int) -> Answer:
    order = view.schematic_order
    if not 1 <= position <= len(order):
        raise ValueError(f"schematic has no position {position}")
    trace = [f"Schematic order is {' -> '.join(order)}; position {position} is {order[position - 1]}."]
    return Answer(order[position - 1], trace)


def between_equipment(view: ScenarioView, left_id: str, right_id: str) -> Answer:
    order = view.schematic_order
    if left_id not in order or right_id not in order:
        raise ValueError("both endpoints must be in the schematic")
    left, right = order.index(left_id), order.index(right_id)
    if abs(left - right) != 2:
        raise ValueError(f"{left_id} and {right_id} are not separated by exactly one node")
    middle = order[min(left, right) + 1]
    trace = [
        f"Schematic order is {' -> '.join(order)}.",
        f"{left_id} and {right_id} are separated by exactly one node: {middle}.",
    ]
    return Answer(middle, trace)


# --------------------------------------------------------------------------------------
# Family F: anomaly detection
# --------------------------------------------------------------------------------------
def anomaly_equipment(view: ScenarioView) -> Answer:
    if not view.anomalies:
        raise ValueError("scenario has no injected anomaly")
    anomaly = view.anomalies[0]
    trace = [
        f"Recorded anomaly: {anomaly.description}.",
        f"The equipment is {anomaly.equipment_id}.",
    ]
    return Answer(anomaly.equipment_id, trace)


def anomaly_displayed_status(view: ScenarioView) -> Answer:
    if not view.anomalies:
        raise ValueError("scenario has no injected anomaly")
    anomaly = view.anomalies[0]
    trace = [f"{anomaly.equipment_id} displays {anomaly.displayed} while its readings imply {anomaly.implied}."]
    return Answer(anomaly.displayed, trace)


def anomaly_implied_status(view: ScenarioView) -> Answer:
    if not view.anomalies:
        raise ValueError("scenario has no injected anomaly")
    anomaly = view.anomalies[0]
    trace = [f"{anomaly.equipment_id} readings imply {anomaly.implied} against the displayed thresholds."]
    return Answer(anomaly.implied, trace)


def count_by_status(view: ScenarioView, status: Status) -> Answer:
    count = sum(1 for e in view.equipment if e.status is status)
    trace = [f"{count} of {len(view.equipment)} equipment items display {status.value}."]
    return Answer(str(count), trace)
