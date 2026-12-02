"""Rendering package."""

from .render import build_html
from .screenshot import read_manifest, render_scenario, write_manifest
from .theme import PALETTES, palette_for

__all__ = ["build_html", "render_scenario", "read_manifest", "write_manifest", "PALETTES", "palette_for"]
