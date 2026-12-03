"""A bar chart of a history series must plot the current value, not the oldest.

This is a regression test for a real defect: `render_bar_chart` took `values[0]`, the first
point of the history series, so a "highest current value" question was answered from the
wrong end of the series. The chart disagreed with the numeric tile beside it, and the DOM
re-derivation correctly rejected the task — which is how the bug surfaced.
"""

from __future__ import annotations

from opsight.renderer.charts import ChartSpec, render_bar_chart
from opsight.renderer.theme import PALETTES, Theme


def _palette():
    return PALETTES[Theme.DARK]


def test_bar_chart_plots_the_last_value_of_a_history_series():
    spec = ChartSpec(
        element_id="chart-multi-vibration",
        title="Vibration history",
        series=[
            ("A-100", [1.0, 2.0, 3.0, 9.0], "#fff"),
            ("B-200", [8.0, 7.0, 6.0, 2.0], "#fff"),
        ],
        width=400,
        height=160,
        kind="bar",
    )
    svg = render_bar_chart(spec, _palette())

    # A-100 ends at 9.0 and B-200 ends at 2.0, so A-100 must be the taller bar.
    assert 'data-series="A-100" data-value="9.000000"' in svg
    assert 'data-series="B-200" data-value="2.000000"' in svg


def test_bar_chart_does_not_plot_the_first_value():
    spec = ChartSpec(
        element_id="chart-multi-vibration",
        title="Vibration history",
        series=[("A-100", [1.0, 2.0, 3.0, 9.0], "#fff")],
        width=400,
        height=160,
        kind="bar",
    )
    svg = render_bar_chart(spec, _palette())

    assert 'data-value="9.000000"' in svg
    assert 'data-value="1.000000"' not in svg


def test_bar_chart_handles_an_empty_series():
    spec = ChartSpec(
        element_id="chart-empty",
        title="Empty",
        series=[("A-100", [], "#fff")],
        width=400,
        height=160,
        kind="bar",
    )
    svg = render_bar_chart(spec, _palette())
    assert 'data-value="0.000000"' in svg
