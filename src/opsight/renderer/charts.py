"""Inline SVG chart primitives.

Charts are emitted as real SVG geometry with axis labels and gridlines, so a model has to
read the plotted line against the axis rather than a number printed next to it.  Each
chart carries ``data-element-id`` on its root group; the renderer later reads the *painted*
polyline points and tick positions back out of the DOM to build the render manifest.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .theme import Palette


@dataclass(frozen=True)
class ChartSpec:
    element_id: str
    title: str
    series: list[tuple[str, list[float], str]]  # (label, values, colour)
    width: int
    height: int
    y_unit: str = ""
    y_min: float | None = None
    y_max: float | None = None
    x_labels: list[str] | None = None
    threshold: float | None = None
    threshold_label: str = ""
    kind: str = "line"


def _nice_bounds(values: list[float], pad: float = 0.12) -> tuple[float, float]:
    low, high = min(values), max(values)
    if math.isclose(low, high):
        low, high = low - 1.0, high + 1.0
    span = high - low
    return low - span * pad, high + span * pad


def _ticks(low: float, high: float, count: int = 4) -> list[float]:
    if math.isclose(low, high):
        return [low]
    raw = (high - low) / count
    magnitude = 10 ** math.floor(math.log10(raw))
    for factor in (1, 2, 2.5, 5, 10):
        step = factor * magnitude
        if step >= raw:
            break
    start = math.ceil(low / step) * step
    ticks = []
    value = start
    while value <= high + step * 0.001:
        ticks.append(round(value, 6))
        value += step
    return ticks


def _fmt(value: float) -> str:
    if abs(value) >= 100:
        return f"{value:.0f}"
    if abs(value) >= 10:
        return f"{value:.1f}".rstrip("0").rstrip(".")
    return f"{value:.1f}"


def render_line_chart(spec: ChartSpec, palette: Palette) -> str:
    pad_left, pad_right, pad_top, pad_bottom = 44, 12, 26, 22
    plot_w = spec.width - pad_left - pad_right
    plot_h = spec.height - pad_top - pad_bottom

    all_values = [v for _, values, _ in spec.series for v in values]
    if spec.threshold is not None:
        all_values = all_values + [spec.threshold]
    low = spec.y_min if spec.y_min is not None else _nice_bounds(all_values)[0]
    high = spec.y_max if spec.y_max is not None else _nice_bounds(all_values)[1]
    if math.isclose(low, high):
        high = low + 1.0

    def x_at(index: int, total: int) -> float:
        if total <= 1:
            return pad_left + plot_w / 2
        return pad_left + plot_w * index / (total - 1)

    def y_at(value: float) -> float:
        return pad_top + plot_h * (1 - (value - low) / (high - low))

    parts: list[str] = []
    parts.append(
        f'<svg class="chart" width="{spec.width}" height="{spec.height}" '
        f'viewBox="0 0 {spec.width} {spec.height}" data-element-id="{spec.element_id}" '
        f'data-chart-kind="{spec.kind}" data-y-min="{low:.6f}" data-y-max="{high:.6f}" '
        f'data-plot-top="{pad_top}" data-plot-height="{plot_h}" '
        f'data-plot-left="{pad_left}" data-plot-width="{plot_w}">'
    )
    parts.append(
        f'<text class="chart-title" x="0" y="14" fill="{palette.text_muted}" '
        f'font-size="11" font-weight="600">{_escape(spec.title)}</text>'
    )

    for tick in _ticks(low, high):
        y = y_at(tick)
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.2f}" x2="{pad_left + plot_w}" y2="{y:.2f}" '
            f'stroke="{palette.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text class="chart-tick" data-tick-value="{tick:.6f}" x="{pad_left - 6}" y="{y + 3.5:.2f}" '
            f'text-anchor="end" fill="{palette.text_dim}" font-size="9">{_fmt(tick)}</text>'
        )

    if spec.threshold is not None:
        y = y_at(spec.threshold)
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.2f}" x2="{pad_left + plot_w}" y2="{y:.2f}" '
            f'stroke="{palette.critical}" stroke-width="1.2" stroke-dasharray="5 3" '
            f'data-threshold="{spec.threshold:.6f}"/>'
        )
        if spec.threshold_label:
            parts.append(
                f'<text x="{pad_left + plot_w - 2}" y="{y - 4:.2f}" text-anchor="end" '
                f'fill="{palette.critical}" font-size="9">{_escape(spec.threshold_label)}</text>'
            )

    for series_index, (label, values, colour) in enumerate(spec.series):
        points = " ".join(f"{x_at(i, len(values)):.2f},{y_at(v):.2f}" for i, v in enumerate(values))
        parts.append(
            f'<polyline class="chart-series" data-series="{_escape(label)}" '
            f'data-series-index="{series_index}" points="{points}" fill="none" '
            f'stroke="{colour}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for i, value in enumerate(values):
            parts.append(
                f'<circle cx="{x_at(i, len(values)):.2f}" cy="{y_at(value):.2f}" r="2.2" '
                f'fill="{colour}"/>'
            )

    if spec.x_labels:
        total = len(spec.x_labels)
        for i, label in enumerate(spec.x_labels):
            parts.append(
                f'<text x="{x_at(i, total):.2f}" y="{spec.height - 6}" text-anchor="middle" '
                f'fill="{palette.text_dim}" font-size="9">{_escape(label)}</text>'
            )

    if len(spec.series) > 1:
        legend_x = pad_left
        for label, _, colour in spec.series:
            parts.append(
                f'<rect x="{legend_x}" y="{spec.height - 20}" width="7" height="7" rx="1.5" fill="{colour}"/>'
            )
            parts.append(
                f'<text x="{legend_x + 11}" y="{spec.height - 13}" fill="{palette.text_muted}" '
                f'font-size="9">{_escape(label)}</text>'
            )
            legend_x += 14 + 6.2 * len(label)

    parts.append("</svg>")
    return "".join(parts)


def render_bar_chart(spec: ChartSpec, palette: Palette) -> str:
    pad_left, pad_right, pad_top, pad_bottom = 44, 12, 26, 26
    plot_w = spec.width - pad_left - pad_right
    plot_h = spec.height - pad_top - pad_bottom

    labels = [label for label, _, _ in spec.series]
    # A bar chart of a history series shows the *current* value, which is the last point.
    # Taking the first point plotted the oldest reading and made the chart disagree with
    # the numeric tile beside it, so a "highest current value" question was answered from
    # the wrong end of the series.
    values = [values[-1] if values else 0.0 for _, values, _ in spec.series]
    low = 0.0
    high = max(values) * 1.15 if values else 1.0
    if high <= low:
        # An all-zero series would divide by zero in the y mapping.
        high = low + 1.0

    def y_at(value: float) -> float:
        return pad_top + plot_h * (1 - (value - low) / (high - low))

    slot = plot_w / max(len(values), 1)
    bar_w = min(slot * 0.55, 46)

    parts: list[str] = []
    parts.append(
        f'<svg class="chart" width="{spec.width}" height="{spec.height}" '
        f'viewBox="0 0 {spec.width} {spec.height}" data-element-id="{spec.element_id}" '
        f'data-chart-kind="bar" data-y-min="{low:.6f}" data-y-max="{high:.6f}" '
        f'data-plot-top="{pad_top}" data-plot-height="{plot_h}" '
        f'data-plot-left="{pad_left}" data-plot-width="{plot_w}">'
    )
    parts.append(
        f'<text class="chart-title" x="0" y="14" fill="{palette.text_muted}" '
        f'font-size="11" font-weight="600">{_escape(spec.title)}</text>'
    )
    for tick in _ticks(low, high):
        y = y_at(tick)
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.2f}" x2="{pad_left + plot_w}" y2="{y:.2f}" '
            f'stroke="{palette.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text class="chart-tick" data-tick-value="{tick:.6f}" x="{pad_left - 6}" '
            f'y="{y + 3.5:.2f}" text-anchor="end" fill="{palette.text_dim}" font-size="9">{_fmt(tick)}</text>'
        )

    for index, ((label, _, colour), value) in enumerate(zip(spec.series, values)):
        centre = pad_left + slot * (index + 0.5)
        top = y_at(value)
        parts.append(
            f'<rect class="chart-bar" data-series="{_escape(label)}" data-value="{value:.6f}" '
            f'x="{centre - bar_w / 2:.2f}" y="{top:.2f}" width="{bar_w:.2f}" '
            f'height="{pad_top + plot_h - top:.2f}" rx="2" fill="{colour}"/>'
        )
        parts.append(
            f'<text x="{centre:.2f}" y="{spec.height - 8}" text-anchor="middle" '
            f'fill="{palette.text_muted}" font-size="9">{_escape(label)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def render_chart(spec: ChartSpec, palette: Palette) -> str:
    if spec.kind == "bar":
        return render_bar_chart(spec, palette)
    return render_line_chart(spec, palette)


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
