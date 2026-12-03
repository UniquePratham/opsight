"""Evidence validation and the DOM-derived scenario view.

``view_from_manifest`` is the heart of the independent check.  It rebuilds a
``ScenarioView`` using *only* what the renderer painted: text read from the DOM, chart
geometry read from the SVG, and node order read from the schematic.  Running the same
answer calculator over this view and over the scenario view must produce the same answer.

If it does not, the question depends on something the screenshot does not show.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..schemas import (
    AlarmView,
    AnomalyView,
    EquipmentView,
    MaintenanceView,
    Metric,
    MetricThreshold,
    ProductionLineView,
    RenderManifest,
    ScenarioView,
    Severity,
    Status,
)

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


class EvidenceError(RuntimeError):
    """Raised when the rendered DOM cannot support the scenario it claims to show."""


def _parse_number(text: str) -> float | None:
    match = _NUMBER.search(text.replace(",", ""))
    return float(match.group(0)) if match else None


def _metric_from_element(element_id: str) -> Metric | None:
    for metric in Metric:
        if element_id.endswith(f"-{metric.value}"):
            return metric
    return None


def view_from_manifest(manifest: RenderManifest) -> ScenarioView:
    """Rebuild the scenario view from painted DOM text and SVG geometry."""
    elements = {e.element_id: e for e in manifest.elements}

    # -- thresholds ---------------------------------------------------------------
    thresholds: dict[Metric, MetricThreshold] = {}
    for metric in Metric:
        warning_el = elements.get(f"threshold-{metric.value}-warning")
        critical_el = elements.get(f"threshold-{metric.value}-critical")
        if warning_el is None or critical_el is None:
            raise EvidenceError(f"threshold table does not show {metric.value}")
        warning = _parse_number(warning_el.text)
        critical = _parse_number(critical_el.text)
        if warning is None or critical is None:
            raise EvidenceError(f"threshold values for {metric.value} are not readable")
        thresholds[metric] = MetricThreshold(
            warning=warning,
            critical=critical,
            unit=_unit_for(metric),
        )

    # -- equipment ----------------------------------------------------------------
    equipment: list[EquipmentView] = []
    for element_id, element in elements.items():
        match = re.fullmatch(r"equip-(.+)-card", element_id)
        if not match:
            continue
        equipment_id = match.group(1)
        readings: dict[Metric, float] = {}
        for metric in Metric:
            reading_el = elements.get(f"equip-{equipment_id}-{metric.value}")
            if reading_el is None:
                continue
            value = _parse_number(reading_el.text)
            if value is not None:
                readings[metric] = value
        if len(readings) != len(Metric):
            raise EvidenceError(f"{equipment_id} does not show all five readings")
        status_el = elements.get(f"equip-{equipment_id}-status")
        if status_el is None:
            raise EvidenceError(f"{equipment_id} does not show a status label")
        status = _status_from_text(status_el.text)
        type_el = elements.get(f"equip-{equipment_id}-type")
        line_el = elements.get(f"equip-{equipment_id}-line")
        equipment.append(
            EquipmentView(
                id=equipment_id,
                type=type_el.text if type_el else "",
                line=line_el.text if line_el else "",
                readings=readings,
                status=status,
            )
        )

    # A hero panel presents one machine outside the equipment grid; read it the same way.
    hero_id_el = elements.get("hero-id")
    if hero_id_el is not None and hero_id_el.text.strip():
        hero_id = hero_id_el.text.strip()
        if hero_id not in {item.id for item in equipment}:
            readings = {}
            for metric in Metric:
                reading_el = elements.get(f"hero-{metric.value}")
                if reading_el is None:
                    continue
                value = _parse_number(reading_el.text)
                if value is not None:
                    readings[metric] = value
            status_el = elements.get("hero-status")
            if len(readings) == len(Metric) and status_el is not None:
                type_el = elements.get("hero-type")
                line_el = elements.get("hero-line")
                equipment.append(
                    EquipmentView(
                        id=hero_id,
                        type=type_el.text if type_el else "",
                        line=line_el.text if line_el else "",
                        readings=readings,
                        status=_status_from_text(status_el.text),
                    )
                )

    if not equipment:
        raise EvidenceError("no equipment cards were rendered")

    # -- schematic order ----------------------------------------------------------
    nodes: list[tuple[int, str]] = []
    for element_id, element in elements.items():
        match = re.fullmatch(r"schematic-node-(.+)", element_id)
        if not match:
            continue
        position = _position_from_manifest(manifest, element_id)
        nodes.append((position, match.group(1)))
    nodes.sort()
    schematic_order = [equipment_id for _, equipment_id in nodes]
    if schematic_order:
        equipment = [
            item.model_copy(update={"schematic_index": schematic_order.index(item.id)})
            if item.id in schematic_order
            else item
            for item in equipment
        ]

    # -- alarms -------------------------------------------------------------------
    alarms: list[AlarmView] = []
    for index in range(32):
        equipment_el = elements.get(f"alarm-{index}-equipment")
        if equipment_el is None:
            break
        message_el = elements.get(f"alarm-{index}-message")
        severity = _severity_from_manifest(manifest, f"alarm-{index}")
        alarms.append(
            AlarmView(
                equipment_id=equipment_el.text.strip(),
                severity=severity,
                message=message_el.text if message_el else "",
            )
        )

    # -- maintenance --------------------------------------------------------------
    maintenance: list[MaintenanceView] = []
    for index in range(32):
        equipment_el = elements.get(f"maintenance-{index}-equipment")
        if equipment_el is None:
            break
        note_el = elements.get(f"maintenance-{index}-note")
        maintenance.append(
            MaintenanceView(
                equipment_id=equipment_el.text.strip(),
                note=note_el.text if note_el else "",
                due_in_days=0,
                severity=Severity.INFO,
            )
        )

    # -- production ---------------------------------------------------------------
    production: list[ProductionLineView] = []
    for element_id, element in elements.items():
        match = re.fullmatch(r"production-(.+)-units", element_id)
        if not match:
            continue
        slug = match.group(1)
        line = slug.replace("-", " ").title()
        units = _parse_number(element.text)
        efficiency_el = elements.get(f"production-{slug}-efficiency")
        efficiency = _parse_number(efficiency_el.text) if efficiency_el else 0.0
        if units is None:
            continue
        production.append(
            ProductionLineView(
                line=line,
                units_produced=int(units),
                efficiency_pct=efficiency or 0.0,
                rate_series=[],
                target_rate=0.0,
            )
        )

    # -- history from chart geometry ----------------------------------------------
    history = _history_from_charts(manifest, [e.id for e in equipment])

    # -- anomalies ----------------------------------------------------------------
    anomalies: list[AnomalyView] = []
    for item in equipment:
        implied = _implied_status(item, thresholds)
        if implied is not item.status:
            anomalies.append(
                AnomalyView(
                    kind="status_mismatch",
                    equipment_id=item.id,
                    description=f"{item.id} displays {item.status.value} while readings imply {implied.value}",
                    displayed=item.status.value,
                    implied=implied.value,
                )
            )

    return ScenarioView(
        equipment=equipment,
        thresholds=thresholds,
        alarms=alarms,
        history=history,
        production=production,
        maintenance=maintenance,
        anomalies=anomalies,
        schematic_order=schematic_order,
    )


def _implied_status(equipment: EquipmentView, thresholds: dict[Metric, MetricThreshold]) -> Status:
    worst = Status.NORMAL
    for metric, value in equipment.readings.items():
        status = thresholds[metric].classify(value)
        if status is Status.CRITICAL:
            return Status.CRITICAL
        if status is Status.WARNING:
            worst = Status.WARNING
    return worst


def _unit_for(metric: Metric) -> str:
    from ..schemas import METRIC_UNITS

    return METRIC_UNITS[metric]


def _status_from_text(text: str) -> Status:
    upper = text.strip().upper()
    for status in Status:
        if status.value in upper:
            return status
    raise EvidenceError(f"unrecognised status text {text!r}")


def _severity_from_manifest(manifest: RenderManifest, element_id: str) -> Severity:
    element = manifest.find(element_id)
    if element is None:
        return Severity.INFO
    # The severity is painted as the row's own text; fall back to INFO when unreadable.
    for severity in Severity:
        if severity.value in element.text.upper():
            return severity
    return Severity.INFO


def _position_from_manifest(manifest: RenderManifest, element_id: str) -> int:
    """Read a schematic node's ordinal position from its painted left-to-right order.

    The DOM does not expose ``data-position`` through the manifest, so position is derived
    from the painted geometry: nodes are ordered by their bounding box, top row first.
    """
    element = manifest.element(element_id)
    left, top, _, _ = element.bbox_normalized
    # Quantise the row so nodes on the same visual row sort left-to-right.
    return int(round(top * 1000)) * 1000 + int(round(left * 1000))


def _history_from_charts(manifest: RenderManifest, equipment_ids: list[str]) -> dict[str, dict[Metric, list[float]]]:
    """Recover each series' values by inverting the painted SVG geometry.

    The chart's y-axis mapping is published on the SVG element (``data-y-min``,
    ``data-y-max``, ``data-plot-top``, ``data-plot-height``), so a plotted point's value is
    recoverable from its pixel position.  This is a genuine read of the rendered chart, not
    a copy of the generator's series.

    Any chart whose series are labelled with equipment identifiers contributes, so a layout
    that shows per-machine charts instead of one multi-series chart is read the same way.
    """
    history: dict[str, dict[Metric, list[float]]] = {equipment_id: {} for equipment_id in equipment_ids}
    for element in manifest.elements:
        if element.kind != "chart" or element.chart_axis is None:
            continue
        metric = _metric_from_element(element.element_id)
        if metric is None:
            continue
        axis = element.chart_axis
        span = axis.y_max - axis.y_min
        if span <= 0 or axis.plot_height <= 0:
            continue
        for series in element.chart_series:
            if series.label not in history or not series.points:
                continue
            if series.value is not None:
                # A bar publishes the value it encodes. Its `y` is the top edge, so
                # inverting the geometry would recover the wrong number.
                values = [round(series.value, 1)]
            else:
                values = [
                    round(axis.y_max - (y - axis.plot_top) / axis.plot_height * span, 1)
                    for _, y in series.points
                ]
            # A bar chart plots one value per machine, so it contributes a single current
            # reading rather than a series. Recording it as a one-point series would let it
            # overwrite a longer line series for the same metric, so it is only used when no
            # line series exists for that metric.
            existing = history[series.label].get(metric)
            if existing is None:
                history[series.label][metric] = values
            elif len(values) > len(existing):
                history[series.label][metric] = values
    return history
