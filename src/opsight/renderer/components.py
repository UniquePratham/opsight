"""Reusable dashboard components.

Every component that a question may depend on carries a ``data-element-id``.  The renderer
reads those IDs back out of the live DOM after painting, so the evidence manifest is
derived from what was actually drawn rather than from what the template intended to draw.
"""

from __future__ import annotations

from ..schemas import (
    METRIC_LABELS,
    METRIC_UNITS,
    Alarm,
    Equipment,
    MaintenanceNote,
    Metric,
    MetricThreshold,
    ProductionLine,
    Scenario,
    Severity,
    Status,
)
from .charts import ChartSpec, render_chart
from .theme import Palette

STATUS_CLASS = {
    Status.NORMAL: "st-normal",
    Status.WARNING: "st-warning",
    Status.CRITICAL: "st-critical",
}

SEVERITY_CLASS = {
    Severity.INFO: "st-info",
    Severity.WARNING: "st-warning",
    Severity.CRITICAL: "st-critical",
}


def esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def fmt(value: float, decimals: int = 1) -> str:
    return f"{value:.{decimals}f}"


def status_pill(equipment: Equipment, element_id: str) -> str:
    return (
        f'<span class="pill {STATUS_CLASS[equipment.status]}" data-element-id="{element_id}" '
        f'data-status="{equipment.status.value}">{equipment.status.value}</span>'
    )


def metric_tile(
    equipment: Equipment,
    metric: Metric,
    threshold: MetricThreshold,
    palette: Palette,
    element_id: str,
    compact: bool = False,
) -> str:
    value = equipment.readings[metric]
    status = threshold.classify(value)
    unit = METRIC_UNITS[metric]
    label = METRIC_LABELS[metric]
    return (
        f'<div class="metric {"metric-compact" if compact else ""}">'
        f'<div class="metric-label">{esc(label)}</div>'
        f'<div class="metric-value {STATUS_CLASS[status]}" data-element-id="{element_id}" '
        f'data-metric="{metric.value}" data-value="{fmt(value)}">'
        f'<span class="num">{fmt(value)}</span><span class="unit">{esc(unit)}</span></div>'
        f"</div>"
    )


def equipment_card(
    equipment: Equipment,
    thresholds: dict[Metric, MetricThreshold],
    palette: Palette,
    metrics: tuple[Metric, ...] = tuple(Metric),
    compact: bool = False,
) -> str:
    tiles = "".join(
        metric_tile(
            equipment,
            metric,
            thresholds[metric],
            palette,
            f"equip-{equipment.id}-{metric.value}",
            compact=compact,
        )
        for metric in metrics
    )
    return (
        f'<article class="card equip-card {"equip-compact" if compact else ""}" '
        f'data-element-id="equip-{equipment.id}-card" data-equipment="{equipment.id}">'
        f'<header class="equip-head">'
        f'<span class="equip-id" data-element-id="equip-{equipment.id}-id">{esc(equipment.id)}</span>'
        f"{status_pill(equipment, f'equip-{equipment.id}-status')}"
        f"</header>"
        f'<div class="equip-type" data-element-id="equip-{equipment.id}-type">{esc(equipment.type)}</div>'
        f'<div class="equip-line" data-element-id="equip-{equipment.id}-line">{esc(equipment.line)}</div>'
        f'<div class="metric-row">{tiles}</div>'
        f"</article>"
    )


def threshold_table(thresholds: dict[Metric, MetricThreshold], palette: Palette, compact: bool = False) -> str:
    rows = []
    for metric in Metric:
        threshold = thresholds[metric]
        rows.append(
            f'<tr><td class="th-metric">{esc(METRIC_LABELS[metric])}</td>'
            f'<td class="num" data-element-id="threshold-{metric.value}-warning" '
            f'data-threshold="{metric.value}" data-level="warning">{fmt(threshold.warning)}</td>'
            f'<td class="num" data-element-id="threshold-{metric.value}-critical" '
            f'data-threshold="{metric.value}" data-level="critical">{fmt(threshold.critical)}</td>'
            f'<td class="th-unit">{esc(threshold.unit)}</td></tr>'
        )
    return (
        f'<section class="panel thresholds {"thresholds-compact" if compact else ""}" '
        'data-element-id="panel-thresholds">'
        '<h2 class="panel-title">Alarm Thresholds</h2>'
        '<table class="data-table"><thead><tr><th>Metric</th><th>Warning</th>'
        "<th>Critical</th><th>Unit</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></section>"
    )


def threshold_table_wide(thresholds: dict[Metric, MetricThreshold], palette: Palette, columns: int = 2) -> str:
    """A multi-column threshold table for short viewports.

    Same data, fewer rows, so the panel fits a 720p dashboard without dropping any
    threshold.  Every value keeps its own ``data-element-id``, so the DOM-derived view is
    identical to the tall variant.
    """
    cells = []
    for metric in Metric:
        threshold = thresholds[metric]
        cells.append(
            f'<div class="th-cell"><span class="th-metric">{esc(METRIC_LABELS[metric])}</span>'
            f'<span class="num" data-element-id="threshold-{metric.value}-warning" '
            f'data-threshold="{metric.value}" data-level="warning">{fmt(threshold.warning)}</span>'
            f'<span class="num" data-element-id="threshold-{metric.value}-critical" '
            f'data-threshold="{metric.value}" data-level="critical">{fmt(threshold.critical)}</span>'
            f'<span class="th-unit">{esc(threshold.unit)}</span></div>'
        )
    return (
        '<section class="panel thresholds thresholds-compact" data-element-id="panel-thresholds">'
        '<h2 class="panel-title">Alarm Thresholds <span class="th-legend">warn / crit</span></h2>'
        f'<div class="th-grid" style="grid-template-columns: repeat({columns}, minmax(0, 1fr))">'
        f'{"".join(cells)}</div></section>'
    )


def alarm_panel(alarms: list[Alarm], palette: Palette, limit: int | None = None) -> str:
    shown = alarms[:limit] if limit else alarms
    if not shown:
        body = '<div class="empty">No active alarms</div>'
    else:
        rows = []
        for index, alarm in enumerate(shown):
            rows.append(
                f'<li class="alarm-row" data-element-id="alarm-{index}" '
                f'data-severity="{alarm.severity.value}" data-equipment="{alarm.equipment_id}">'
                f'<span class="sev {SEVERITY_CLASS[alarm.severity]}">{alarm.severity.value}</span>'
                f'<span class="alarm-eq" data-element-id="alarm-{index}-equipment">'
                f"{esc(alarm.equipment_id)}</span>"
                f'<span class="alarm-msg" data-element-id="alarm-{index}-message">'
                f"{esc(alarm.message)}</span></li>"
            )
        body = f'<ul class="alarm-list">{"".join(rows)}</ul>'
    return (
        '<section class="panel alarms" data-element-id="panel-alarms">'
        f'<h2 class="panel-title">Active Alarms <span class="count">{len(shown)}</span></h2>'
        f"{body}</section>"
    )


def maintenance_panel(notes: list[MaintenanceNote], palette: Palette) -> str:
    if not notes:
        body = '<div class="empty">No scheduled maintenance</div>'
    else:
        rows = []
        for index, note in enumerate(notes):
            rows.append(
                f'<li class="maint-row" data-element-id="maintenance-{index}" '
                f'data-equipment="{note.equipment_id}">'
                f'<span class="maint-eq" data-element-id="maintenance-{index}-equipment">'
                f"{esc(note.equipment_id)}</span>"
                f'<span class="maint-note" data-element-id="maintenance-{index}-note">'
                f"{esc(note.note)}</span>"
                f'<span class="maint-due">in {note.due_in_days}d</span></li>'
            )
        body = f'<ul class="maint-list">{"".join(rows)}</ul>'
    return (
        '<section class="panel maintenance" data-element-id="panel-maintenance">'
        '<h2 class="panel-title">Maintenance Queue</h2>'
        f"{body}</section>"
    )


def history_chart(
    scenario: Scenario,
    equipment: Equipment,
    metric: Metric,
    palette: Palette,
    width: int,
    height: int,
    element_id: str | None = None,
    show_threshold: bool = True,
) -> str:
    series = scenario.history[equipment.id][metric]
    threshold = scenario.thresholds[metric]
    labels = [f"T-{len(series) - 1 - i}" if i < len(series) - 1 else "now" for i in range(len(series))]
    spec = ChartSpec(
        element_id=element_id or f"chart-{equipment.id}-{metric.value}",
        title=f"{equipment.id} {METRIC_LABELS[metric]} ({METRIC_UNITS[metric]})",
        series=[(equipment.id, series, palette.series[0])],
        width=width,
        height=height,
        threshold=threshold.critical if show_threshold else None,
        threshold_label="critical" if show_threshold else "",
        x_labels=labels,
    )
    return render_chart(spec, palette)


def multi_series_chart(
    scenario: Scenario,
    metric: Metric,
    palette: Palette,
    width: int,
    height: int,
    element_id: str,
    equipment_ids: list[str] | None = None,
    kind: str = "line",
) -> str:
    ids = equipment_ids or [e.id for e in scenario.equipment]
    series = []
    for index, equipment_id in enumerate(ids):
        values = scenario.history[equipment_id][metric]
        series.append((equipment_id, values, palette.series[index % len(palette.series)]))
    spec = ChartSpec(
        element_id=element_id,
        title=f"{METRIC_LABELS[metric]} history ({METRIC_UNITS[metric]})",
        series=series,
        width=width,
        height=height,
        kind=kind,
    )
    return render_chart(spec, palette)


def production_chart(scenario: Scenario, palette: Palette, width: int, height: int, element_id: str) -> str:
    series = [
        (line.line, line.rate_series, palette.series[index % len(palette.series)])
        for index, line in enumerate(scenario.production)
    ]
    spec = ChartSpec(
        element_id=element_id,
        title="Production rate (units/h)",
        series=series,
        width=width,
        height=height,
    )
    return render_chart(spec, palette)


def production_panel(scenario: Scenario, palette: Palette) -> str:
    rows = []
    for line in scenario.production:
        rows.append(
            f'<tr data-element-id="production-{line.line.replace(" ", "-").lower()}">'
            f'<td class="prod-line">{esc(line.line)}</td>'
            f'<td class="num" data-element-id="production-{line.line.replace(" ", "-").lower()}-units">'
            f"{line.units_produced:,}</td>"
            f'<td class="num" data-element-id="production-{line.line.replace(" ", "-").lower()}-efficiency">'
            f"{fmt(line.efficiency_pct)}%</td>"
            f'<td class="num">{fmt(line.target_rate)}</td></tr>'
        )
    return (
        '<section class="panel production" data-element-id="panel-production">'
        '<h2 class="panel-title">Production Summary</h2>'
        '<table class="data-table"><thead><tr><th>Line</th><th>Units</th>'
        "<th>Efficiency</th><th>Target</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></section>"
    )


def schematic_rows(width: int, count: int) -> int:
    """How many rows a schematic of ``count`` nodes needs at ``width`` px."""
    min_node_w, max_gap = 62, 34
    per_row = max(1, min(count, int((width + max_gap) // (min_node_w + max_gap))))
    return max(1, -(-count // per_row))


def schematic_height(width: int, count: int) -> int:
    """The height a schematic needs so its rows are never clipped."""
    rows = schematic_rows(width, count)
    return rows * 46 + (rows - 1) * 16


def schematic(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    """A process schematic that wraps into rows when the panel is narrow.

    Node order is the scenario's ``schematic_index``, so "which machine is between X and Y"
    has exactly one answer and the spatial family can rely on it.  Node width and the number
    of nodes per row are both derived from the available width, so the diagram can never
    overflow its panel regardless of equipment count.
    """
    ordered = sorted(scenario.equipment, key=lambda e: e.schematic_index)
    count = len(ordered)
    if count == 0:  # pragma: no cover - scenarios always have equipment
        return '<svg class="schematic" width="0" height="0"></svg>'

    min_node_w = 62
    max_node_w = 104
    max_gap = 34
    per_row = max(1, min(count, int((width + max_gap) // (min_node_w + max_gap))))
    rows = [ordered[i : i + per_row] for i in range(0, count, per_row)]

    node_w = min(max_node_w, max(min_node_w, (width - max_gap * (per_row - 1)) / per_row))
    node_h = 46
    row_gap = 16
    total_h = len(rows) * node_h + (len(rows) - 1) * row_gap
    y0 = max(0.0, (height - total_h) / 2)
    font_id = 12 if node_w >= 84 else 10
    font_type = 9 if node_w >= 84 else 8

    parts = [
        f'<svg class="schematic" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'preserveAspectRatio="xMidYMid meet" data-element-id="schematic">'
    ]
    position = 0
    for row_index, row in enumerate(rows):
        gap = (width - node_w * len(row)) / max(len(row) - 1, 1) if len(row) > 1 else 0
        gap = max(8.0, min(gap, max_gap))
        total_w = node_w * len(row) + gap * (len(row) - 1)
        start_x = max(0.0, (width - total_w) / 2)
        y = y0 + row_index * (node_h + row_gap)

        for index in range(len(row) - 1):
            x1 = start_x + index * (node_w + gap) + node_w
            x2 = start_x + (index + 1) * (node_w + gap)
            mid = (x1 + x2) / 2
            parts.append(
                f'<line x1="{x1:.1f}" y1="{y + node_h / 2:.1f}" x2="{x2:.1f}" y2="{y + node_h / 2:.1f}" '
                f'stroke="{palette.chart_axis}" stroke-width="2"/>'
            )
            parts.append(
                f'<path d="M {mid - 3.5:.1f} {y + node_h / 2 - 3.5:.1f} L {mid + 3.5:.1f} {y + node_h / 2:.1f} '
                f'L {mid - 3.5:.1f} {y + node_h / 2 + 3.5:.1f} Z" fill="{palette.chart_axis}"/>'
            )

        for index, equipment in enumerate(row):
            x = start_x + index * (node_w + gap)
            colour = {
                Status.NORMAL: palette.normal,
                Status.WARNING: palette.warning,
                Status.CRITICAL: palette.critical,
            }[equipment.status]
            parts.append(
                f'<g class="schematic-node" data-element-id="schematic-node-{equipment.id}" '
                f'data-equipment="{equipment.id}" data-position="{position}">'
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{node_w:.1f}" height="{node_h}" rx="6" '
                f'fill="{palette.panel_alt}" stroke="{colour}" stroke-width="1.6"/>'
                f'<text x="{x + node_w / 2:.1f}" y="{y + 20:.1f}" text-anchor="middle" '
                f'fill="{palette.text}" font-size="{font_id}" font-weight="700">{esc(equipment.id)}</text>'
                f'<text x="{x + node_w / 2:.1f}" y="{y + 34:.1f}" text-anchor="middle" '
                f'fill="{palette.text_muted}" font-size="{font_type}">{esc(_short_type(equipment.type, node_w))}</text>'
                f"</g>"
            )
            position += 1
    parts.append("</svg>")
    return "".join(parts)


def _short_type(name: str, node_w: float = 104) -> str:
    limit = max(6, int(node_w / 6.2))
    return name if len(name) <= limit else name[: limit - 1] + "\u2026"


def header(scenario: Scenario, palette: Palette) -> str:
    return (
        '<header class="topbar" data-element-id="header">'
        f'<div class="brand"><span class="brand-mark"></span>'
        f'<span class="brand-name">OPSIGHT</span></div>'
        f'<div class="facility" data-element-id="facility">{esc(scenario.facility)}'
        f'<span class="area" data-element-id="area">{esc(scenario.area)}</span></div>'
        f'<div class="topbar-right">'
        f'<span class="clock" data-element-id="timestamp">{esc(scenario.timestamp)}</span>'
        f'<span class="live"><span class="dot"></span>LIVE</span>'
        f"</div></header>"
    )


def kpi_strip(scenario: Scenario, palette: Palette) -> str:
    critical = sum(1 for e in scenario.equipment if e.status is Status.CRITICAL)
    warning = sum(1 for e in scenario.equipment if e.status is Status.WARNING)
    normal = sum(1 for e in scenario.equipment if e.status is Status.NORMAL)
    avg_eff = sum(p.efficiency_pct for p in scenario.production) / max(len(scenario.production), 1)
    return (
        '<div class="kpi-strip" data-element-id="kpi-strip">'
        f'<div class="kpi"><span class="kpi-label">Equipment</span>'
        f'<span class="kpi-value" data-element-id="kpi-equipment-count">{len(scenario.equipment)}</span></div>'
        f'<div class="kpi"><span class="kpi-label">Critical</span>'
        f'<span class="kpi-value st-critical" data-element-id="kpi-critical-count">{critical}</span></div>'
        f'<div class="kpi"><span class="kpi-label">Warning</span>'
        f'<span class="kpi-value st-warning" data-element-id="kpi-warning-count">{warning}</span></div>'
        f'<div class="kpi"><span class="kpi-label">Normal</span>'
        f'<span class="kpi-value st-normal" data-element-id="kpi-normal-count">{normal}</span></div>'
        f'<div class="kpi"><span class="kpi-label">Avg efficiency</span>'
        f'<span class="kpi-value" data-element-id="kpi-avg-efficiency">{fmt(avg_eff)}%</span></div>'
        "</div>"
    )
