"""Playwright screenshot capture and DOM-derived render manifest.

The manifest is built by *reading the painted page*, not by re-deriving what the template
intended.  Every element a question can depend on is located by ``data-element-id``, its
bounding box is measured in the live layout, and chart geometry is read from the SVG
attributes that were actually rendered.  That is what makes the evidence manifest an
independent record rather than a second copy of the generator's intent.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..schemas import (
    ChartAxis,
    ChartSeries,
    RenderManifest,
    RenderedElement,
    Scenario,
)
from .render import build_html

# Elements whose painted text is the authoritative value for a question.
TEXT_SELECTOR = "[data-element-id]"

_EXTRACT_JS = r"""
() => {
  const out = [];
  const seen = new Set();
  const nodes = document.querySelectorAll('[data-element-id]');
  for (const el of nodes) {
    const id = el.getAttribute('data-element-id');
    if (!id || seen.has(id)) continue;
    seen.add(id);
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    const visible =
      rect.width > 0 && rect.height > 0 &&
      style.visibility !== 'hidden' && style.display !== 'none' &&
      parseFloat(style.opacity || '1') > 0.05 &&
      el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
    let covered = 0;
    let sampled = 0;
    for (const fx of [0.2, 0.5, 0.8]) for (const fy of [0.25, 0.5, 0.75]) {
      const hit = document.elementFromPoint(rect.left + rect.width * fx, rect.top + rect.height * fy);
      sampled++;
      if (!hit || !(hit === el || el.contains(hit) || hit.contains(el))) covered++;
    }
    let clipped = rect.left < 0 || rect.top < 0 || rect.right > innerWidth || rect.bottom > innerHeight;
    for (let ancestor = el.parentElement; ancestor; ancestor = ancestor.parentElement) {
      const a = getComputedStyle(ancestor), r = ancestor.getBoundingClientRect();
      if (/(hidden|clip|auto|scroll)/.test(a.overflowX) && (rect.left < r.left - 0.5 || rect.right > r.right + 0.5)) clipped = true;
      if (/(hidden|clip|auto|scroll)/.test(a.overflowY) && (rect.top < r.top - 0.5 || rect.bottom > r.bottom + 0.5)) clipped = true;
    }
    const entry = {
      element_id: id,
      text: (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' '),
      bbox: [rect.left, rect.top, rect.right, rect.bottom],
      visible: visible,
      occlusion_fraction: sampled ? covered / sampled : 1,
      clipped,
      font_size_px: parseFloat(style.fontSize),
      kind: 'text',
      attrs: {},
    };
    for (const attr of el.attributes) {
      if (attr.name.startsWith('data-')) entry.attrs[attr.name.slice(5)] = attr.value;
    }
    if (el.tagName.toLowerCase() === 'svg' && el.classList.contains('chart')) {
      entry.kind = 'chart';
      const series = [];
      for (const poly of el.querySelectorAll('polyline.chart-series')) {
        const pts = (poly.getAttribute('points') || '').trim().split(/\s+/).filter(Boolean).map(p => {
          const [x, y] = p.split(',').map(Number);
          return [x, y];
        });
        series.push({ label: poly.getAttribute('data-series'), points: pts });
      }
      for (const bar of el.querySelectorAll('rect.chart-bar')) {
        series.push({
          label: bar.getAttribute('data-series'),
          points: [[Number(bar.getAttribute('x')), Number(bar.getAttribute('y'))]],
          value: Number(bar.getAttribute('data-value')),
        });
      }
      entry.series = series;
      entry.ticks = Array.from(el.querySelectorAll('text.chart-tick')).map(t => [
        Number(t.getAttribute('data-tick-value')),
        Number(t.getAttribute('y')),
      ]);
      entry.x_labels = Array.from(el.querySelectorAll('text')).map(t => t.textContent.trim());
    }
    if (el.classList.contains('schematic-node')) entry.kind = 'node';
    if (el.classList.contains('panel')) entry.kind = 'panel';
    out.push(entry);
  }
  return out;
}
"""

_OVERFLOW_JS = r"""
() => {
  const doc = document.documentElement;
  const overflow = {
    scrollWidth: doc.scrollWidth,
    scrollHeight: doc.scrollHeight,
    clientWidth: doc.clientWidth,
    clientHeight: doc.clientHeight,
  };
  // Any element whose painted box escapes the viewport is clipped in the screenshot.
  const clipped = [];
  for (const el of document.querySelectorAll('[data-element-id]')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.right > doc.clientWidth + 0.5 || r.bottom > doc.clientHeight + 0.5 || r.left < -0.5 || r.top < -0.5) {
      clipped.push({
        element_id: el.getAttribute('data-element-id'),
        bbox: [r.left, r.top, r.right, r.bottom],
      });
    }
  }
  return { overflow, clipped };
}
"""


def _normalize_bbox(bbox: list[float], width: int, height: int) -> tuple[float, float, float, float]:
    left, top, right, bottom = bbox
    return (
        round(max(0.0, min(1.0, left / width)), 6),
        round(max(0.0, min(1.0, top / height)), 6),
        round(max(0.0, min(1.0, right / width)), 6),
        round(max(0.0, min(1.0, bottom / height)), 6),
    )


def _to_elements(raw: list[dict], width: int, height: int) -> list[RenderedElement]:
    elements: list[RenderedElement] = []
    for item in raw:
        bbox = _normalize_bbox(item["bbox"], width, height)
        chart_series: list[ChartSeries] = []
        chart_axis: ChartAxis | None = None
        chart_kind: str | None = None
        if item["kind"] == "chart":
            attrs = item.get("attrs") or {}
            chart_kind = attrs.get("chart-kind")
            for series in item.get("series") or []:
                chart_series.append(
                    ChartSeries(
                        label=str(series.get("label") or ""),
                        points=[(float(x), float(y)) for x, y in series.get("points") or []],
                    )
                )
            if {"y-min", "y-max", "plot-top", "plot-height"} <= set(attrs):
                chart_axis = ChartAxis(
                    y_min=float(attrs["y-min"]),
                    y_max=float(attrs["y-max"]),
                    plot_top=float(attrs["plot-top"]),
                    plot_height=float(attrs["plot-height"]),
                    ticks=[(float(v), float(y)) for v, y in (item.get("ticks") or [])],
                )
        elements.append(
            RenderedElement(
                element_id=item["element_id"],
                text=item["text"],
                bbox_normalized=bbox,
                visible=bool(item["visible"]),
                occlusion_fraction=item.get("occlusion_fraction"),
                clipped=item.get("clipped"),
                font_size_px=item.get("font_size_px"),
                kind=item["kind"],
                chart_series=chart_series,
                chart_axis=chart_axis,
                chart_kind=chart_kind,
            )
        )
    return elements


def render_scenario(
    scenario: Scenario,
    output_dir: Path,
    *,
    settle_ms: int = 120,
    device_scale_factor: int = 1,
    browser=None,
    strict: bool = True,
) -> RenderManifest:
    """Render one scenario to ``output_dir/image.png`` and return its manifest.

    With ``strict`` (the default) a dashboard whose content escapes the viewport raises
    ``RenderOverflowError``.  A clipped dashboard silently produces tasks whose evidence is
    not in the screenshot, which is the exact failure mode the validator exists to prevent,
    so it is caught at the source instead.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    html = build_html(scenario)
    html_path = output_dir / "dashboard.html"
    html_path.write_text(html, encoding="utf-8")
    image_path = output_dir / "image.png"

    width = scenario.resolution.width
    height = scenario.resolution.height

    if browser is not None:
        raw, overflow = _capture(browser, html_path, image_path, width, height, settle_ms, device_scale_factor)
    else:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            instance = playwright.chromium.launch(args=["--force-color-profile=srgb", "--font-render-hinting=none"])
            try:
                raw, overflow = _capture(
                    instance, html_path, image_path, width, height, settle_ms, device_scale_factor
                )
            finally:
                instance.close()

    if strict and overflow["clipped"]:
        names = ", ".join(item["element_id"] for item in overflow["clipped"][:6])
        raise RenderOverflowError(
            f"{scenario.scenario_id} ({scenario.layout.value}, {scenario.resolution.label}) "
            f"clips {len(overflow['clipped'])} element(s) outside the viewport: {names}"
        )

    digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
    return RenderManifest(
        scenario_id=scenario.scenario_id,
        layout=scenario.layout,
        theme=scenario.theme,
        resolution=scenario.resolution,
        elements=_to_elements(raw, width, height),
        image_sha256=digest,
        image_path=str(image_path),
    )


class RenderOverflowError(RuntimeError):
    """Raised when a dashboard's content does not fit the configured viewport."""


def _capture(
    browser, html_path: Path, image_path: Path, width: int, height: int, settle_ms: int, dsf: int
) -> tuple[list[dict], dict]:
    context = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=dsf,
        reduced_motion="reduce",
    )
    try:
        page = context.new_page()
        page.goto(html_path.resolve().as_uri(), wait_until="load")
        page.wait_for_timeout(settle_ms)
        page.screenshot(path=str(image_path), full_page=False, animations="disabled")
        return page.evaluate(_EXTRACT_JS), page.evaluate(_OVERFLOW_JS)
    finally:
        context.close()


def write_manifest(manifest: RenderManifest, path: Path) -> None:
    path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2), encoding="utf-8")


def read_manifest(path: Path) -> RenderManifest:
    return RenderManifest.model_validate(json.loads(path.read_text(encoding="utf-8")))
