"""HTML assembly for a dashboard page."""

from __future__ import annotations

from ..schemas import Scenario
from .layouts import missing_required_panels, render_layout
from .styles import build_css
from .theme import palette_for


def build_html(scenario: Scenario) -> str:
    palette = palette_for(scenario.theme)
    width = scenario.resolution.width
    height = scenario.resolution.height
    body = render_layout(scenario, palette, width, height)
    missing = missing_required_panels(body)
    if missing:
        raise LayoutInvariantError(
            f"layout {scenario.layout.value} did not emit required panel(s): {', '.join(missing)}"
        )
    css = build_css(palette, width, height)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="{scenario.theme.value}" data-layout="{scenario.layout.value}">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width={width}, initial-scale=1"/>
<title>{scenario.facility} - {scenario.area}</title>
<style>{css}</style>
</head>
<body class="layout-{scenario.layout.value} theme-{scenario.theme.value}">
{body}
</body>
</html>
"""


class LayoutInvariantError(RuntimeError):
    """Raised when a layout omits a panel the validation pipeline depends on."""
