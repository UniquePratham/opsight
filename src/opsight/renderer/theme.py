"""Design tokens for the four rendering themes.

Every colour a dashboard uses comes from here.  That is what makes a theme a real theme
rather than a background swap, and it is what lets the validator assert a contrast floor
on every text element without special-casing a layout.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..schemas import Theme


@dataclass(frozen=True)
class Palette:
    name: str
    page_bg: str
    panel_bg: str
    panel_alt: str
    border: str
    text: str
    text_muted: str
    text_dim: str
    accent: str
    accent_soft: str
    normal: str
    warning: str
    critical: str
    info: str
    chart_grid: str
    chart_axis: str
    series: tuple[str, ...]
    header_bg: str
    is_dark: bool


DARK = Palette(
    name="dark",
    page_bg="#0d1117",
    panel_bg="#161b22",
    panel_alt="#1c2330",
    border="#2b3441",
    text="#e6edf3",
    text_muted="#9aa7b4",
    text_dim="#6e7b8a",
    accent="#4c9aff",
    accent_soft="#1b2f4d",
    normal="#3fb950",
    warning="#d29922",
    critical="#f85149",
    info="#58a6ff",
    chart_grid="#232c38",
    chart_axis="#3d4757",
    series=("#4c9aff", "#3fb950", "#d29922", "#f85149", "#a371f7", "#39c5cf"),
    header_bg="#10151c",
    is_dark=True,
)

LIGHT = Palette(
    name="light",
    page_bg="#f4f6f9",
    panel_bg="#ffffff",
    panel_alt="#f7f9fc",
    border="#d8dee7",
    text="#1b2430",
    text_muted="#5a6675",
    text_dim="#7d8896",
    accent="#1f6feb",
    accent_soft="#e7f0ff",
    normal="#1a7f37",
    warning="#9a6700",
    critical="#cf222e",
    info="#0969da",
    chart_grid="#e6ebf2",
    chart_axis="#b9c2cf",
    series=("#1f6feb", "#1a7f37", "#9a6700", "#cf222e", "#8250df", "#0f8b8d"),
    header_bg="#ffffff",
    is_dark=False,
)

HIGH_CONTRAST = Palette(
    name="high_contrast",
    page_bg="#000000",
    panel_bg="#0a0a0a",
    panel_alt="#141414",
    border="#5c5c5c",
    text="#ffffff",
    text_muted="#d6d6d6",
    text_dim="#a8a8a8",
    accent="#00d4ff",
    accent_soft="#00303a",
    normal="#00e676",
    warning="#ffd400",
    critical="#ff3b30",
    info="#00d4ff",
    chart_grid="#2a2a2a",
    chart_axis="#6b6b6b",
    series=("#00d4ff", "#00e676", "#ffd400", "#ff3b30", "#c77dff", "#00ffc8"),
    header_bg="#000000",
    is_dark=True,
)

COMPACT = Palette(
    name="compact",
    page_bg="#1a1d21",
    panel_bg="#22262b",
    panel_alt="#282d33",
    border="#343a41",
    text="#dfe4ea",
    text_muted="#98a1ab",
    text_dim="#6f7883",
    accent="#7aa2f7",
    accent_soft="#26314a",
    normal="#73d13d",
    warning="#e0a800",
    critical="#e5534b",
    info="#7aa2f7",
    chart_grid="#2c3238",
    chart_axis="#454c55",
    series=("#7aa2f7", "#73d13d", "#e0a800", "#e5534b", "#bb9af7", "#2ac3de"),
    header_bg="#1a1d21",
    is_dark=True,
)

PALETTES: dict[Theme, Palette] = {
    Theme.DARK: DARK,
    Theme.LIGHT: LIGHT,
    Theme.HIGH_CONTRAST: HIGH_CONTRAST,
    Theme.COMPACT: COMPACT,
}


def palette_for(theme: Theme) -> Palette:
    return PALETTES[theme]


# Typography scale, in px, at the reference 1440x900 viewport.  Layouts scale these with a
# single root font-size so a 1280x720 render stays legible.
TYPE_SCALE = {
    "micro": 10,
    "small": 11,
    "body": 12,
    "label": 13,
    "title": 15,
    "heading": 18,
    "display": 26,
}
