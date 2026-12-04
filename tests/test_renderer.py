"""Renderer tests: screenshots, layout invariants, DOM manifest and overflow gate."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from opsight.generator import GenerationRequest, generate_scenario
from opsight.renderer import build_html, render_scenario
from opsight.renderer.layouts import REQUIRED_PANELS, missing_required_panels
from opsight.renderer.render import LayoutInvariantError
from opsight.renderer.screenshot import RenderOverflowError
from opsight.schemas import Complexity, Layout, Resolution, Theme

pytestmark = pytest.mark.slow


def _scenario(layout: Layout, theme: Theme = Theme.DARK, width: int = 1440, height: int = 900):
    return generate_scenario(
        GenerationRequest(
            scenario_id="OPS-8001",
            seed=1234,
            layout=layout,
            theme=theme,
            complexity=Complexity.MODERATE,
            resolution=Resolution(width=width, height=height),
        )
    )


@pytest.mark.parametrize("layout", list(Layout))
def test_every_layout_renders_a_screenshot(layout, tmp_path):
    scenario = _scenario(layout)
    manifest = render_scenario(scenario, tmp_path / layout.value)
    image = Path(manifest.image_path)
    assert image.exists()
    assert image.stat().st_size > 10_000
    assert manifest.image_sha256 == hashlib.sha256(image.read_bytes()).hexdigest()


@pytest.mark.parametrize("layout", list(Layout))
def test_every_layout_emits_required_panels(layout):
    scenario = _scenario(layout)
    html = build_html(scenario)
    assert missing_required_panels(html) == []


def test_layout_invariant_raises_when_a_panel_is_missing(monkeypatch):
    from opsight.renderer import render as render_module

    monkeypatch.setattr(render_module, "render_layout", lambda *args, **kwargs: "<div>empty</div>")
    with pytest.raises(LayoutInvariantError):
        render_module.build_html(_scenario(Layout.GRID))


@pytest.mark.parametrize("resolution", [(1280, 720), (1440, 900), (1600, 900)])
def test_screenshot_dimensions_match_the_requested_resolution(resolution, tmp_path):
    from PIL import Image

    scenario = _scenario(Layout.GRID, width=resolution[0], height=resolution[1])
    manifest = render_scenario(scenario, tmp_path / f"{resolution[0]}x{resolution[1]}")
    with Image.open(manifest.image_path) as image:
        assert image.size == resolution


def test_manifest_contains_every_equipment_reading(tmp_path, scenario):
    manifest = render_scenario(scenario, tmp_path)
    ids = manifest.ids()
    for equipment in scenario.equipment:
        for metric in equipment.readings:
            assert f"equip-{equipment.id}-{metric.value}" in ids


def test_manifest_contains_thresholds_and_schematic(tmp_path, scenario):
    manifest = render_scenario(scenario, tmp_path)
    ids = manifest.ids()
    assert "panel-thresholds" in ids
    assert "schematic" in ids
    for equipment in scenario.equipment:
        assert f"schematic-node-{equipment.id}" in ids


def test_chart_geometry_is_recorded(tmp_path, scenario):
    manifest = render_scenario(scenario, tmp_path)
    charts = [element for element in manifest.elements if element.kind == "chart"]
    assert charts
    for chart in charts:
        assert chart.chart_axis is not None, f"{chart.element_id} has no axis mapping"
        assert chart.chart_axis.y_max > chart.chart_axis.y_min
        assert chart.chart_series, f"{chart.element_id} has no series"


def test_schematic_is_not_classified_as_a_chart(tmp_path, scenario):
    manifest = render_scenario(scenario, tmp_path)
    schematic = manifest.element("schematic")
    assert schematic.kind != "chart"


def test_overflow_gate_rejects_a_clipped_dashboard(tmp_path, monkeypatch):
    """A dashboard whose content escapes the viewport must fail loudly."""
    from opsight.renderer import screenshot as screenshot_module

    scenario = _scenario(Layout.GRID)
    original = screenshot_module._capture

    def clipped_capture(*args, **kwargs):
        raw, overflow = original(*args, **kwargs)
        overflow["clipped"] = [{"element_id": "panel-thresholds", "bbox": [0, 0, 9999, 9999]}]
        return raw, overflow

    monkeypatch.setattr(screenshot_module, "_capture", clipped_capture)
    with pytest.raises(RenderOverflowError):
        render_scenario(scenario, tmp_path)


def test_render_is_deterministic_for_the_same_scenario(tmp_path):
    scenario = _scenario(Layout.SIDEBAR)
    first = render_scenario(scenario, tmp_path / "a")
    second = render_scenario(scenario, tmp_path / "b")
    assert first.image_sha256 == second.image_sha256


def test_theme_changes_the_rendered_pixels(tmp_path):
    dark = render_scenario(_scenario(Layout.GRID, theme=Theme.DARK), tmp_path / "dark")
    light = render_scenario(_scenario(Layout.GRID, theme=Theme.LIGHT), tmp_path / "light")
    assert dark.image_sha256 != light.image_sha256


@pytest.mark.parametrize("count", [4, 6, 7])
def test_short_grid_does_not_cover_equipment_readings(tmp_path, count):
    scenario = generate_scenario(GenerationRequest(scenario_id="OPS-8200", seed=42,
        layout=Layout.GRID, theme=Theme.LIGHT, complexity=Complexity.DENSE,
        resolution=Resolution(width=1280, height=720), equipment_count=count))
    manifest = render_scenario(scenario, tmp_path / str(count))
    for element in manifest.elements:
        if element.element_id.startswith("equip-"):
            assert not element.clipped, element.element_id
            assert element.occlusion_fraction <= 0.2, element.element_id
