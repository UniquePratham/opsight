"""The dashboard stylesheet, generated from a palette.

One stylesheet serves every layout.  Layout differences come from the body class and the
grid definitions, so a theme change cannot silently break a layout.
"""

from __future__ import annotations

from .theme import Palette


def build_css(palette: Palette, width: int, height: int) -> str:
    p = palette
    scale = 1.0 if width >= 1440 else 0.94
    return f"""
:root {{
  --page-bg: {p.page_bg};
  --panel-bg: {p.panel_bg};
  --panel-alt: {p.panel_alt};
  --border: {p.border};
  --text: {p.text};
  --text-muted: {p.text_muted};
  --text-dim: {p.text_dim};
  --accent: {p.accent};
  --accent-soft: {p.accent_soft};
  --normal: {p.normal};
  --warning: {p.warning};
  --critical: {p.critical};
  --info: {p.info};
  --header-bg: {p.header_bg};
  --radius: 6px;
  --gap: 12px;
}}

* {{ box-sizing: border-box; }}

html, body {{
  margin: 0;
  padding: 0;
  width: {width}px;
  height: {height}px;
  overflow: hidden;
  background: var(--page-bg);
  color: var(--text);
  font-family: Inter, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  font-size: {round(12 * scale, 2)}px;
  font-variant-numeric: tabular-nums;
  -webkit-font-smoothing: antialiased;
}}

.num, .metric-value, .data-table td.num, .kpi-value {{
  font-family: "JetBrains Mono", "Cascadia Mono", Consolas, monospace;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.2px;
}}

/* ---------- top bar ---------- */
.topbar {{
  display: flex;
  align-items: center;
  gap: 18px;
  height: 46px;
  padding: 0 16px;
  background: var(--header-bg);
  border-bottom: 1px solid var(--border);
}}
.brand {{ display: flex; align-items: center; gap: 8px; }}
.brand-mark {{
  width: 14px; height: 14px; border-radius: 3px;
  background: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}}
.brand-name {{ font-weight: 700; letter-spacing: 1.6px; font-size: 12px; }}
.facility {{ font-weight: 600; font-size: 13px; display: flex; align-items: baseline; gap: 10px; }}
.facility .area {{ color: var(--text-muted); font-weight: 400; font-size: 11px; }}
.topbar-right {{ margin-left: auto; display: flex; align-items: center; gap: 14px; }}
.clock {{ color: var(--text-muted); font-size: 11px; font-family: "JetBrains Mono", Consolas, monospace; }}
.live {{ display: flex; align-items: center; gap: 5px; font-size: 10px; letter-spacing: 1px; color: var(--normal); }}
.live .dot {{ width: 6px; height: 6px; border-radius: 50%; background: var(--normal); }}

/* ---------- KPI strip ---------- */
.kpi-strip {{
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr;
  gap: 1px;
  background: var(--border);
  border-bottom: 1px solid var(--border);
}}
.kpi {{
  background: var(--panel-bg);
  padding: 8px 14px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}}
.kpi-label {{ font-size: 10px; text-transform: uppercase; letter-spacing: 0.7px; color: var(--text-dim); }}
.kpi-value {{ font-size: 18px; font-weight: 700; }}

/* ---------- body shells ---------- */
.body {{ padding: var(--gap); display: grid; gap: var(--gap); }}
.body-grid {{ grid-template-columns: repeat(3, 1fr); grid-auto-rows: max-content; align-content: start; }}
.body-grid .span-2 {{ grid-column: span 2; }}
.body-grid .span-3 {{ grid-column: span 3; }}
.body-sidebar {{ grid-template-columns: 1fr; align-content: start; }}
.body-columns {{ grid-template-columns: repeat(3, 1fr); align-content: stretch; grid-template-rows: minmax(0, 1fr); }}
.body-columns .col {{ display: flex; flex-direction: column; gap: var(--gap); min-width: 0; height: 100%; }}
.body-hero {{ grid-template-columns: 1.55fr 1fr; align-content: start; }}
.body-alarm {{ grid-template-columns: 1.7fr 1fr; align-content: start; }}
.body-alarm > .alarm-main {{ display: flex; flex-direction: column; gap: var(--gap); min-width: 0; }}
.body-charts {{ grid-template-columns: 1fr 300px; align-content: start; }}
.body-charts > .chart-main {{ display: flex; flex-direction: column; gap: var(--gap); min-width: 0; }}
.body-charts > .chart-side {{ display: flex; flex-direction: column; gap: var(--gap); min-width: 0; height: auto; }}
.body-charts > .chart-side > .panel {{ flex: 0 0 auto; }}

/* Fill the viewport so no layout leaves a dead band at the bottom. */
.body {{
  height: calc({height}px - 46px);
  align-content: start;
}}
.kpi-strip + .body {{ height: calc({height}px - 46px - 52px); }}
.shell .body {{ height: calc({height}px - 46px); }}
.body > .panel {{ min-height: 0; }}
.body-columns > .col,
.body-hero > .hero-side,
.body-alarm > .alarm-side {{
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  height: 100%;
  min-height: 0;
}}
.body-columns > .col > .panel,
.body-hero > .hero-side > .panel,
.body-alarm > .alarm-side > .panel {{ flex: 0 0 auto; min-height: 0; }}
.body-columns > .col > .panel:last-child,
.body-hero > .hero-side > .panel:last-child,
.body-alarm > .alarm-side > .panel:last-child {{ flex: 1 1 auto; }}
.shell {{ display: grid; grid-template-columns: 168px 1fr; height: calc({height}px - 46px); }}
.rail {{
  background: var(--panel-bg);
  border-right: 1px solid var(--border);
  padding: 14px 0;
  display: flex;
  flex-direction: column;
}}
.nav {{ list-style: none; margin: 0; padding: 0; }}
.nav-item {{
  padding: 9px 16px;
  font-size: 12px;
  color: var(--text-muted);
  border-left: 2px solid transparent;
}}
.nav-item.active {{
  color: var(--text);
  background: var(--accent-soft);
  border-left-color: var(--accent);
  font-weight: 600;
}}
.rail-foot {{ margin-top: auto; padding: 12px 16px; font-size: 11px; color: var(--text-muted); }}
.muted {{ color: var(--text-dim); }}

/* ---------- panels ---------- */
.panel {{
  background: var(--panel-bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 10px 12px 12px;
  min-width: 0;
}}
.panel-title {{
  margin: 0 0 9px;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.9px;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  gap: 8px;
}}
.panel-title .count {{
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 9px;
  padding: 0 6px;
  font-size: 10px;
  color: var(--text);
}}
.two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: var(--gap); }}

/* ---------- equipment ---------- */
.equip-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 9px; }}
.equip-grid-compact {{ grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 6px; }}
.equip-grid-compact .equip-card {{ padding: 5px 7px 6px; }}
.equip-grid-compact .equip-id {{ font-size: 11px; }}
.equip-grid-compact .equip-type {{ font-size: 9px; }}
.equip-grid-compact .equip-line {{ font-size: 8px; }}
.equip-grid-compact .metric-row {{ gap: 3px 6px; margin-top: 4px; }}
.equip-grid-compact .metric-label {{ font-size: 8px; }}
.equip-grid-compact .metric-value {{ font-size: 11px; }}
.equip-grid-compact .pill {{ font-size: 8px; padding: 1px 4px; }}
.equip-card {{
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 8px 10px 9px;
}}
.equip-head {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; }}
.equip-id {{ font-weight: 700; font-size: 13px; letter-spacing: 0.3px; }}
.equip-type {{ font-size: 10px; color: var(--text-muted); margin-top: 1px; }}
.equip-line {{ font-size: 9px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.6px; }}
.metric-row {{ display: flex; flex-wrap: wrap; gap: 6px 10px; margin-top: 7px; }}
.metric {{ display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1 1 44px; }}
.metric-label {{
  font-size: 9px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: var(--text-dim);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.metric-value {{ font-size: 14px; font-weight: 700; white-space: nowrap; }}
.metric-value .unit {{ font-size: 9px; font-weight: 400; color: var(--text-muted); margin-left: 2px; }}
.metric-compact .metric-value {{ font-size: 12px; }}

/* ---------- status ---------- */
.pill {{
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.6px;
  padding: 2px 6px;
  border-radius: 3px;
  border: 1px solid currentColor;
  white-space: nowrap;
}}
.st-normal {{ color: var(--normal); }}
.st-warning {{ color: var(--warning); }}
.st-critical {{ color: var(--critical); }}
.st-info {{ color: var(--info); }}
.pill.st-normal {{ background: color-mix(in srgb, var(--normal) 14%, transparent); }}
.pill.st-warning {{ background: color-mix(in srgb, var(--warning) 16%, transparent); }}
.pill.st-critical {{ background: color-mix(in srgb, var(--critical) 16%, transparent); }}

/* ---------- alarms ---------- */
.alarm-list, .maint-list {{ list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 5px; }}
.alarm-row, .maint-row {{
  display: grid;
  grid-template-columns: 62px 62px 1fr;
  align-items: center;
  gap: 8px;
  padding: 5px 7px;
  background: var(--panel-alt);
  border-radius: 4px;
  border-left: 2px solid var(--border);
  font-size: 11px;
}}
.alarm-row[data-severity="CRITICAL"] {{ border-left-color: var(--critical); }}
.alarm-row[data-severity="WARNING"] {{ border-left-color: var(--warning); }}
.alarm-row[data-severity="INFO"] {{ border-left-color: var(--info); }}
.sev {{ font-size: 9px; font-weight: 700; letter-spacing: 0.5px; }}
.alarm-eq, .maint-eq {{ font-weight: 700; font-family: "JetBrains Mono", Consolas, monospace; }}
.alarm-msg, .maint-note {{ color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.maint-row {{ grid-template-columns: 62px 1fr 44px; }}
.maint-due {{ color: var(--text-dim); font-size: 10px; text-align: right; }}
.empty {{ color: var(--text-dim); font-size: 11px; padding: 8px 2px; }}

/* ---------- tables ---------- */
.data-table {{ width: 100%; border-collapse: collapse; font-size: 11px; }}
.data-table th {{
  text-align: left;
  font-size: 9px;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  color: var(--text-dim);
  font-weight: 600;
  padding: 3px 6px;
  border-bottom: 1px solid var(--border);
}}
.data-table td {{ padding: 4px 6px; border-bottom: 1px solid color-mix(in srgb, var(--border) 55%, transparent); }}
.thresholds-compact .data-table td {{ padding: 1px 6px; font-size: 10px; }}
.thresholds-compact .data-table th {{ padding: 1px 6px; font-size: 8px; }}
.thresholds-compact .panel-title {{ margin-bottom: 4px; }}
.thresholds-compact {{ padding: 8px 10px 9px; }}
.th-legend {{ font-size: 8px; font-weight: 400; letter-spacing: 0.3px; color: var(--text-dim); text-transform: none; }}
.th-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 2px 12px; }}
.th-cell {{
  display: grid;
  grid-template-columns: 1fr auto auto auto;
  gap: 5px;
  align-items: baseline;
  font-size: 10px;
  padding: 1px 0;
  min-width: 0;
}}
.th-cell .th-metric {{ color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.th-cell .num {{ text-align: right; font-weight: 600; }}
.th-cell .th-unit {{ color: var(--text-dim); font-size: 9px; min-width: 22px; }}
.data-table td.num {{ text-align: right; }}
.data-table tr:last-child td {{ border-bottom: none; }}
.th-metric {{ color: var(--text-muted); }}
.th-unit {{ color: var(--text-dim); }}
.alarm-table td {{ font-size: 11px; }}

/* ---------- charts ---------- */
.chart-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(0, 1fr)); gap: 10px; }}
.chart-cell {{ min-width: 0; }}
.chart-mosaic {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
.chart-title {{ font-family: Inter, "Segoe UI", sans-serif; }}
svg.chart, svg.schematic {{ display: block; overflow: visible; max-width: 100%; }}
svg.chart {{ width: 100%; height: auto; }}
.chart-cell {{ min-width: 0; min-height: 0; }}

/* ---------- hero layout ---------- */
.hero-panel {{ display: flex; flex-direction: column; gap: 10px; }}
.hero-head {{ display: flex; align-items: flex-start; justify-content: space-between; }}
.hero-id {{ font-size: 26px; font-weight: 800; letter-spacing: -0.5px; }}
.hero-type {{ font-size: 12px; color: var(--text-muted); }}
.hero-line {{ font-size: 10px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.7px; }}
.hero-metrics {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; }}
.hero-metrics .metric {{ background: var(--panel-alt); border-radius: 4px; padding: 6px 8px; }}
.hero-metrics .metric-value {{ font-size: 16px; }}
.hero-side {{ display: flex; flex-direction: column; gap: var(--gap); min-width: 0; }}
.roster {{ display: flex; flex-direction: column; gap: 4px; }}
.roster-row {{
  display: grid;
  grid-template-columns: 62px 1fr 62px 62px;
  align-items: center;
  gap: 8px;
  padding: 5px 7px;
  background: var(--panel-alt);
  border-radius: 4px;
  font-size: 11px;
}}
.roster-id {{ font-weight: 700; font-family: "JetBrains Mono", Consolas, monospace; }}
.roster-type {{ color: var(--text-muted); font-size: 10px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.roster-val {{ text-align: right; font-weight: 600; }}

/* ---------- alarm-focused layout ---------- */
.alarm-hero {{ min-width: 0; display: flex; flex-direction: column; }}
.alarm-hero .alarm-chart {{ margin-top: auto; padding-top: 10px; }}
.alarm-side {{ display: flex; flex-direction: column; gap: var(--gap); min-width: 0; }}
.board {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
.board-cell {{
  display: grid;
  grid-template-columns: 1fr auto;
  grid-template-areas: "id status" "temp status";
  gap: 2px 6px;
  align-items: center;
  background: var(--panel-alt);
  border-radius: 4px;
  padding: 6px 8px;
}}
.board-id {{ grid-area: id; font-weight: 700; font-family: "JetBrains Mono", Consolas, monospace; font-size: 12px; }}
.board-temp {{ grid-area: temp; font-size: 11px; color: var(--text-muted); }}
.board-cell .pill {{ grid-area: status; }}

/* ---------- chart-heavy layout ---------- */
.chart-side {{ display: flex; flex-direction: column; gap: var(--gap); min-width: 0; }}
.body-charts .equip-grid {{ grid-template-columns: 1fr; }}

/* ---------- schematic ---------- */
.schematic {{ width: 100%; }}
/* The schematic panel stretches to fill its column; let the diagram scale into it
   rather than leaving a dead band beneath the nodes. */
.panel:has(> svg.schematic) {{ display: flex; flex-direction: column; }}
.panel > svg.schematic {{ flex: 1 1 auto; min-height: 0; height: 100%; }}
"""
