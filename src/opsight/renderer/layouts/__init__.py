"""Dashboard layouts.

Each layout is a materially different information architecture, not a re-skin: the panels
move, the equipment presentation changes, and the schematic and charts occupy different
regions.  A layout returns the inner HTML of the dashboard body; the page shell, theme CSS
and screenshot are handled by ``render.py``.
"""

from __future__ import annotations

from ...schemas import METRIC_LABELS, Equipment, Layout, Metric, Scenario
from .. import components as C
from ..theme import Palette


def _equipment_grid(
    scenario: Scenario,
    palette: Palette,
    metrics: tuple[Metric, ...],
    compact: bool,
    equipment: list[Equipment] | None = None,
    columns: int | None = None,
) -> str:
    cards = "".join(
        C.equipment_card(equipment_item, scenario.thresholds, palette, metrics=metrics, compact=compact)
        for equipment_item in (equipment if equipment is not None else scenario.equipment)
    )
    style = f' style="grid-template-columns: repeat({columns}, minmax(0, 1fr))"' if columns else ""
    return f'<div class="equip-grid {"equip-grid-compact" if compact else ""}"{style}>{cards}</div>'


def _chart_row(scenario: Scenario, palette: Palette, width: int, height: int, metric: Metric) -> str:
    charts = "".join(
        f'<div class="chart-cell">{C.history_chart(scenario, equipment, metric, palette, width, height)}</div>'
        for equipment in scenario.equipment[:3]
    )
    return f'<div class="chart-row">{charts}</div>'


def layout_grid(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    """Classic grid: KPI strip, equipment cards, thresholds, alarms, schematic, charts."""
    chart_w = int((width - 96) / 3)
    return (
        C.header(scenario, palette)
        + C.kpi_strip(scenario, palette)
        + '<main class="body body-grid">'
        + '<section class="panel span-2" data-element-id="panel-equipment">'
        + '<h2 class="panel-title">Equipment Overview</h2>'
        + _equipment_grid(scenario, palette, tuple(Metric), height <= 720,
                          columns=(4 if len(scenario.equipment) > 6 else 3) if height <= 720 else None)
        + "</section>"
        + C.alarm_panel(scenario.alarms, palette, limit=5)
        + C.threshold_table(scenario.thresholds, palette, compact=height <= 720)
        + '<section class="panel" data-element-id="panel-schematic">'
        + '<h2 class="panel-title">Process Schematic</h2>'
        + C.schematic(
            scenario, palette, int(width / 3) - 40, C.schematic_height(int(width / 3) - 40, len(scenario.equipment))
        )
        + "</section>"
        + '<section class="panel span-2" data-element-id="panel-charts">'
        + '<h2 class="panel-title">Temperature History</h2>'
        + _chart_row(scenario, palette, chart_w, 130 if height <= 720 else 150, Metric.TEMPERATURE)
        + "</section>"
        + C.production_panel(scenario, palette)
        + "</main>"
    )


def layout_sidebar(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    """Persistent left navigation rail, dense right-hand monitoring column.

    The chart row is dropped on short viewports so the schematic and thresholds always fit;
    the layout stays the same information architecture, just with fewer panels.
    """
    nav_items = ["Overview", "Equipment", "Alarms", "Trends", "Maintenance", "Reports"]
    nav = "".join(
        f'<li class="nav-item {"active" if index == 0 else ""}">{item}</li>'
        for index, item in enumerate(nav_items)
    )
    chart_w = int((width - 300) / 2)
    show_charts = height >= 860
    return (
        C.header(scenario, palette)
        + '<div class="shell">'
        + f'<aside class="rail" data-element-id="nav-rail"><ul class="nav">{nav}</ul>'
        + '<div class="rail-foot">Shift B<br/><span class="muted">Operator: J. Okafor</span></div></aside>'
        + '<main class="body body-sidebar">'
        + C.kpi_strip(scenario, palette)
        + '<section class="panel" data-element-id="panel-equipment">'
        + '<h2 class="panel-title">Equipment Overview</h2>'
        + _equipment_grid(scenario, palette, tuple(Metric), False)
        + "</section>"
        + '<div class="two-col">'
        + C.alarm_panel(scenario.alarms, palette, limit=4)
        + C.threshold_table(scenario.thresholds, palette)
        + "</div>"
        + (
            '<section class="panel" data-element-id="panel-charts">'
            + '<h2 class="panel-title">Pressure History</h2>'
            + '<div class="chart-row">'
            + "".join(
                f'<div class="chart-cell">{C.history_chart(scenario, e, Metric.PRESSURE, palette, chart_w, 130)}</div>'
                for e in scenario.equipment[:2]
            )
            + "</div></section>"
            if show_charts
            else ""
        )
        + '<section class="panel" data-element-id="panel-schematic">'
        + '<h2 class="panel-title">Process Schematic</h2>'
        + C.schematic(
            scenario, palette, width - 300, C.schematic_height(width - 300, len(scenario.equipment))
        )
        + "</section>"
        + "</main></div>"
    )


def layout_multi_column(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    """Three independent columns: equipment, alarms+maintenance, charts+production.

    On a short viewport the second chart is dropped so the threshold table always fits;
    the information architecture is unchanged, only the panel count.
    """
    col_w = int((width - 120) / 3)
    roomy = height >= 860
    return (
        C.header(scenario, palette)
        + C.kpi_strip(scenario, palette)
        + '<main class="body body-columns">'
        + '<div class="col">'
        + '<section class="panel" data-element-id="panel-equipment">'
        + '<h2 class="panel-title">Equipment</h2>'
        + _equipment_grid(scenario, palette, tuple(Metric), True, columns=2 if roomy else 3)
        + "</section>"
        + C.threshold_table_wide(scenario.thresholds, palette)
        + "</div>"
        + '<div class="col">'
        + C.alarm_panel(scenario.alarms, palette, limit=4 if roomy else 3)
        + C.maintenance_panel(scenario.maintenance, palette)
        + '<section class="panel" data-element-id="panel-schematic">'
        + '<h2 class="panel-title">Process Schematic</h2>'
        + C.schematic(
            scenario, palette, col_w - 40, C.schematic_height(col_w - 40, len(scenario.equipment))
        )
        + "</section>"
        + "</div>"
        + '<div class="col">'
        + '<section class="panel" data-element-id="panel-charts">'
        + '<h2 class="panel-title">Vibration History</h2>'
        + C.multi_series_chart(
            scenario, Metric.VIBRATION, palette, col_w - 40, 150, "chart-multi-vibration"
        )
        + "</section>"
        + (
            '<section class="panel" data-element-id="panel-charts-2">'
            + '<h2 class="panel-title">Temperature History</h2>'
            + C.multi_series_chart(
                scenario, Metric.TEMPERATURE, palette, col_w - 40, 150, "chart-multi-temperature"
            )
            + "</section>"
            if roomy
            else ""
        )
        + C.production_panel(scenario, palette)
        + "</div></main>"
    )


def layout_equipment_centric(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    """One hero machine with a large chart, the rest as a compact roster.

    The roster carries every reading for every machine, so the rendered DOM supports the
    same questions as any other layout.
    """
    hero = scenario.equipment[0]
    others = scenario.equipment[1:]
    hero_chart_w = int(width * 0.52)
    roster = "".join(
        f'<div class="roster-row" data-element-id="roster-{e.id}">'
        f'<span class="roster-id" data-element-id="roster-{e.id}-id">{C.esc(e.id)}</span>'
        f'<span class="roster-type">{C.esc(e.type)}</span>'
        f'<span class="roster-val num" data-element-id="roster-{e.id}-temperature">'
        f'{C.fmt(e.readings[Metric.TEMPERATURE])}\u00b0C</span>'
        f"{C.status_pill(e, f'roster-{e.id}-status')}</div>"
        for e in others
    )
    return (
        C.header(scenario, palette)
        + '<main class="body body-hero">'
        + '<section class="panel hero-panel" data-element-id="panel-hero">'
        + f'<div class="hero-head"><div><div class="hero-id" data-element-id="hero-id">{C.esc(hero.id)}</div>'
        + f'<div class="hero-type" data-element-id="hero-type">{C.esc(hero.type)}</div>'
        + f'<div class="hero-line" data-element-id="hero-line">{C.esc(hero.line)}</div></div>'
        + C.status_pill(hero, "hero-status")
        + "</div>"
        + '<div class="hero-metrics">'
        + "".join(
            C.metric_tile(hero, metric, scenario.thresholds[metric], palette, f"hero-{metric.value}")
            for metric in Metric
        )
        + "</div>"
        + C.history_chart(scenario, hero, Metric.TEMPERATURE, palette, hero_chart_w, 170, "chart-hero-temperature")
        + '<section class="panel" data-element-id="panel-schematic">'
        + '<h2 class="panel-title">Process Schematic</h2>'
        + C.schematic(
            scenario, palette, hero_chart_w, C.schematic_height(hero_chart_w, len(scenario.equipment))
        )
        + "</section>"
        + "</section>"
        + '<div class="hero-side">'
        + '<section class="panel" data-element-id="panel-roster">'
        + '<h2 class="panel-title">Other Equipment</h2>'
        + f'<div class="roster">{roster}</div></section>'
        + '<section class="panel" data-element-id="panel-equipment">'
        + '<h2 class="panel-title">Equipment Readings</h2>'
        + _equipment_grid(scenario, palette, tuple(Metric), True, equipment=others, columns=2)
        + "</section>"
        + C.alarm_panel(scenario.alarms, palette, limit=2)
        + C.threshold_table_wide(scenario.thresholds, palette, columns=3)
        + "</div></main>"
    )
def layout_alarm_focused(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    """Alarm queue dominates; equipment readings sit beneath it in the main column.

    The main column carries the alarm table, the full equipment readings and the trend
    chart, so the rendered DOM always supports the same questions as any other layout.
    """
    board = "".join(
        f'<div class="board-cell" data-element-id="board-{e.id}">'
        f'<span class="board-id" data-element-id="board-{e.id}-id">{C.esc(e.id)}</span>'
        f'<span class="board-temp num" data-element-id="board-{e.id}-temperature">'
        f'{C.fmt(e.readings[Metric.TEMPERATURE])}\u00b0C</span>'
        f"{C.status_pill(e, f'board-{e.id}-status')}</div>"
        for e in scenario.equipment
    )
    side_w = int(width * 0.34) - 40
    return (
        C.header(scenario, palette)
        + C.kpi_strip(scenario, palette)
        + '<main class="body body-alarm">'
        + '<div class="alarm-main">'
        + '<section class="panel" data-element-id="panel-alarms">'
        + '<h2 class="panel-title">Alarm Queue</h2>'
        + _alarm_table(scenario, palette)
        + "</section>"
        + '<section class="panel" data-element-id="panel-equipment">'
        + '<h2 class="panel-title">Equipment Readings</h2>'
        + _equipment_grid(scenario, palette, tuple(Metric), True)
        + "</section>"
        + '<section class="panel" data-element-id="panel-charts">'
        + '<h2 class="panel-title">Temperature History</h2>'
        + C.multi_series_chart(
            scenario, Metric.TEMPERATURE, palette, int(width * 0.6), 150, "chart-multi-temperature"
        )
        + "</section>"
        + "</div>"
        + '<div class="alarm-side">'
        + '<section class="panel" data-element-id="panel-status-board">'
        + '<h2 class="panel-title">Status Board</h2>'
        + f'<div class="board">{board}</div></section>'
        + C.maintenance_panel(scenario.maintenance, palette)
        + '<section class="panel" data-element-id="panel-schematic">'
        + '<h2 class="panel-title">Process Schematic</h2>'
        + C.schematic(scenario, palette, side_w, C.schematic_height(side_w, len(scenario.equipment)))
        + "</section>"
        + C.threshold_table_wide(scenario.thresholds, palette)
        + "</div></main>"
    )


def _alarm_table(scenario: Scenario, palette: Palette) -> str:
    rows = []
    for index, alarm in enumerate(scenario.alarms):
        rows.append(
            f'<tr data-element-id="alarm-{index}" data-severity="{alarm.severity.value}" '
            f'data-equipment="{alarm.equipment_id}">'
            f'<td><span class="sev {C.SEVERITY_CLASS[alarm.severity]}">{alarm.severity.value}</span></td>'
            f'<td class="alarm-eq" data-element-id="alarm-{index}-equipment">{C.esc(alarm.equipment_id)}</td>'
            f'<td class="alarm-msg" data-element-id="alarm-{index}-message">{C.esc(alarm.message)}</td>'
            f'<td class="muted">{C.esc(scenario.timestamp[11:16])}</td></tr>'
        )
    if not rows:
        return '<div class="empty">No active alarms</div>'
    return (
        '<table class="data-table alarm-table"><thead><tr><th>Severity</th><th>Equipment</th>'
        "<th>Message</th><th>Time</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def layout_chart_heavy(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    """Charts occupy most of the canvas; equipment is a narrow strip.

    The mosaic drops from four charts to two on a short viewport, and the schematic sits
    under the charts rather than in the narrow side column, so the layout never overflows
    regardless of equipment count.
    """
    big_w = int(width * 0.46)
    small_w = int(width * 0.24)
    roomy = height >= 860
    equipment = scenario.equipment
    chart_h = 175 if roomy else 130
    mosaic = (
        f'<div class="chart-cell wide">{C.multi_series_chart(scenario, Metric.TEMPERATURE, palette, big_w, chart_h, "chart-multi-temperature")}</div>'
        f'<div class="chart-cell">{C.multi_series_chart(scenario, Metric.PRESSURE, palette, small_w, chart_h, "chart-multi-pressure")}</div>'
        + (
            f'<div class="chart-cell">{C.production_chart(scenario, palette, small_w, 160, "chart-production")}</div>'
            f'<div class="chart-cell">{C.multi_series_chart(scenario, Metric.VIBRATION, palette, big_w, 160, "chart-multi-vibration", kind="bar")}</div>'
            if roomy
            else ""
        )
    )
    schematic_w = width - 300 - 40
    return (
        C.header(scenario, palette)
        + '<main class="body body-charts">'
        + '<div class="chart-main">'
        + '<section class="panel" data-element-id="panel-charts">'
        + '<h2 class="panel-title">Trend Analysis</h2>'
        + f'<div class="chart-mosaic">{mosaic}</div>'
        + "</section>"
        + '<section class="panel" data-element-id="panel-schematic">'
        + '<h2 class="panel-title">Process Schematic</h2>'
        + C.schematic(
            scenario, palette, schematic_w, C.schematic_height(schematic_w, len(scenario.equipment))
        )
        + "</section>"
        + C.threshold_table_wide(scenario.thresholds, palette, columns=3)
        + "</div>"
        + '<aside class="chart-side">'
        + '<section class="panel" data-element-id="panel-equipment">'
        + '<h2 class="panel-title">Equipment</h2>'
        + _equipment_grid(scenario, palette, tuple(Metric), True, equipment=equipment, columns=2)
        + "</section>"
        + C.alarm_panel(scenario.alarms, palette, limit=2)
        + "</aside></main>"
    )


LAYOUTS = {
    Layout.GRID: layout_grid,
    Layout.SIDEBAR: layout_sidebar,
    Layout.MULTI_COLUMN: layout_multi_column,
    Layout.EQUIPMENT_CENTRIC: layout_equipment_centric,
    Layout.ALARM_FOCUSED: layout_alarm_focused,
    Layout.CHART_HEAVY: layout_chart_heavy,
}


def render_layout(scenario: Scenario, palette: Palette, width: int, height: int) -> str:
    return LAYOUTS[scenario.layout](scenario, palette, width, height)


# Panels every layout must paint, because the DOM-derived scenario view depends on them.
REQUIRED_PANELS: tuple[str, ...] = ("panel-thresholds", "panel-equipment", "panel-schematic")


def missing_required_panels(html: str) -> list[str]:
    """Return the required panels a layout failed to emit.

    This is a structural invariant, not a style check: without the threshold table the
    rendered DOM cannot be read back into a scenario view, so every task on that dashboard
    would be unverifiable.
    """
    return [panel for panel in REQUIRED_PANELS if f'data-element-id="{panel}"' not in html]
