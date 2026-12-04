/**
 * The dashboard renderer.
 *
 * This is the stage that makes the whole project work: it paints a scenario as a real
 * industrial dashboard, then reads back what it actually painted. The manifest it produces
 * is the *only* source the validator is allowed to use, which is what turns "the answer is
 * visible in the image" from an assumption into a measurement.
 *
 * The renderer is deliberately a plain DOM builder rather than a React tree: the manifest
 * must be read from the live DOM after layout, and a React tree would require a commit
 * boundary to guarantee that. Building the nodes directly means the geometry is final the
 * moment `renderDashboard` returns.
 */

import type { PaintedChart, PaintedElement, RenderManifest } from "./factory";
import {
  METRICS,
  METRIC_LABELS,
  METRIC_UNITS,
  type Metric,
  type Scenario,
  type Theme,
} from "./types";

const THEME_TOKENS: Record<Theme, Record<string, string>> = {
  dark: {
    bg: "#0e1116",
    panel: "#151a21",
    panelAlt: "#11161c",
    border: "#242c37",
    text: "#e6ebf2",
    muted: "#8b95a3",
    faint: "#5d6673",
    accent: "#5b9dff",
    normal: "#4ac26b",
    warning: "#d9a441",
    critical: "#f0736a",
    grid: "#232b36",
  },
  light: {
    bg: "#f4f5f7",
    panel: "#ffffff",
    panelAlt: "#fafbfc",
    border: "#dde1e7",
    text: "#161a20",
    muted: "#5f6875",
    faint: "#8d95a1",
    accent: "#1f6feb",
    normal: "#1a7f37",
    warning: "#9a6700",
    critical: "#c0392b",
    grid: "#e6eaf0",
  },
  high_contrast: {
    bg: "#000000",
    panel: "#0a0a0a",
    panelAlt: "#050505",
    border: "#4a4a4a",
    text: "#ffffff",
    muted: "#c8c8c8",
    faint: "#9a9a9a",
    accent: "#4da3ff",
    normal: "#00e05a",
    warning: "#ffc400",
    critical: "#ff4d4d",
    grid: "#2a2a2a",
  },
  compact: {
    bg: "#101418",
    panel: "#171c22",
    panelAlt: "#131820",
    border: "#232a33",
    text: "#dfe5ec",
    muted: "#828c99",
    faint: "#59626e",
    accent: "#4f9cf0",
    normal: "#43b463",
    warning: "#c99a3c",
    critical: "#e06a61",
    grid: "#1f262e",
  },
};

const SERIES_COLOURS = ["#5b9dff", "#4ac26b", "#d9a441", "#f0736a", "#a78bfa", "#3fc9c1", "#e879b9"];

function statusColour(theme: Record<string, string>, status: string): string {
  if (status === "CRITICAL") return theme.critical;
  if (status === "WARNING") return theme.warning;
  return theme.normal;
}

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  style: Partial<CSSStyleDeclaration> = {},
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  Object.assign(node.style, style);
  if (text !== undefined) node.textContent = text;
  return node;
}

/**
 * Paint a scenario and return the manifest of what was painted.
 *
 * The root is positioned off-screen rather than hidden: `display: none` and
 * `visibility: hidden` both produce zero-area boxes, which would make every evidence region
 * degenerate and every task fail validation for the wrong reason.
 */
export function renderDashboard(scenario: Scenario, host: HTMLElement): RenderManifest {
  const theme = THEME_TOKENS[scenario.theme];
  const { width, height } = scenario.resolution;

  const root = el("div", {
    position: "absolute",
    left: "-10000px",
    top: "0",
    width: `${width}px`,
    height: `${height}px`,
    background: theme.bg,
    color: theme.text,
    fontFamily: "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    fontSize: "12px",
    lineHeight: "1.4",
    overflow: "hidden",
    boxSizing: "border-box",
    padding: "14px",
    display: "flex",
    flexDirection: "column",
    gap: "10px",
  });
  root.setAttribute("data-opsight-dashboard", scenario.scenarioId);

  // -- header ---------------------------------------------------------------
  const header = el("div", {
    display: "flex",
    alignItems: "center",
    gap: "14px",
    paddingBottom: "8px",
    borderBottom: `1px solid ${theme.border}`,
  });
  header.appendChild(
    el("span", { fontWeight: "700", fontSize: "13px", letterSpacing: "-0.01em" }, "OPSIGHT"),
  );
  header.appendChild(
    el("span", { color: theme.muted, fontSize: "11px" }, `${scenario.facility} \u00b7 ${scenario.area}`),
  );
  header.appendChild(el("span", { flex: "1" }));
  header.appendChild(el("span", { color: theme.faint, fontSize: "10px" }, scenario.timestamp));
  root.appendChild(header);

  // -- KPI strip ------------------------------------------------------------
  const kpis = el("div", { display: "flex", gap: "10px" });
  const counts = { NORMAL: 0, WARNING: 0, CRITICAL: 0 } as Record<string, number>;
  for (const item of scenario.equipment) counts[item.status] += 1;
  const avgEfficiency =
    scenario.production.reduce((sum, p) => sum + p.efficiencyPct, 0) / scenario.production.length;

  for (const [label, value, colour] of [
    ["EQUIPMENT", String(scenario.equipment.length), theme.text],
    ["CRITICAL", String(counts.CRITICAL), theme.critical],
    ["WARNING", String(counts.WARNING), theme.warning],
    ["NORMAL", String(counts.NORMAL), theme.normal],
    ["AVG EFFICIENCY", `${avgEfficiency.toFixed(1)}%`, theme.text],
  ] as const) {
    const tile = el("div", {
      flex: "1",
      background: theme.panel,
      border: `1px solid ${theme.border}`,
      padding: "7px 9px",
      display: "flex",
      flexDirection: "column",
      gap: "1px",
    });
    tile.appendChild(
      el("span", { fontSize: "8.5px", letterSpacing: "0.08em", color: theme.faint }, label),
    );
    tile.appendChild(
      el("span", { fontSize: "17px", fontWeight: "600", color: colour, fontVariantNumeric: "tabular-nums" }, value),
    );
    kpis.appendChild(tile);
  }
  root.appendChild(kpis);

  // -- body: equipment + right column --------------------------------------
  const body = el("div", { display: "flex", gap: "10px", flex: "1", minHeight: "0" });

  // Equipment panel
  const equipmentPanel = el("div", {
    flex: "1.15",
    background: theme.panel,
    border: `1px solid ${theme.border}`,
    display: "flex",
    flexDirection: "column",
    minWidth: "0",
  });
  equipmentPanel.setAttribute("data-element-id", "panel-equipment");
  equipmentPanel.appendChild(panelTitle("EQUIPMENT", theme));
  const equipmentGrid = el("div", {
    display: "grid",
    gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
    gap: "6px",
    padding: "8px",
    overflow: "hidden",
  });

  for (const item of scenario.equipment) {
    const card = el("div", {
      border: `1px solid ${theme.border}`,
      background: theme.panelAlt,
      padding: "6px 7px",
      display: "flex",
      flexDirection: "column",
      gap: "3px",
      minWidth: "0",
    });
    const head = el("div", { display: "flex", alignItems: "center", gap: "5px" });
    head.appendChild(
      el("span", { fontWeight: "600", fontSize: "11.5px", fontFamily: "ui-monospace, monospace" }, item.id),
    );
    head.appendChild(el("span", { flex: "1" }));
    const statusChip = el(
      "span",
      {
        fontSize: "8px",
        fontWeight: "700",
        letterSpacing: "0.06em",
        padding: "1px 4px",
        color: statusColour(theme, item.status),
        border: `1px solid ${statusColour(theme, item.status)}`,
      },
      item.status,
    );
    statusChip.setAttribute("data-element-id", `equip-${item.id}-status`);
    head.appendChild(statusChip);
    card.appendChild(head);

    card.appendChild(el("span", { fontSize: "9px", color: theme.faint }, item.type));

    const readings = el("div", {
      display: "grid",
      gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
      gap: "2px 6px",
      marginTop: "1px",
    });
    // All five metrics are painted, not just the three the questions usually ask about.
    // The validator re-derives from the painted page, so a metric that is not painted is a
    // metric it cannot read — which would fail every task for the wrong reason.
    for (const metric of METRICS) {
      const cell = el("div", { display: "flex", flexDirection: "column" });
      cell.appendChild(
        el("span", { fontSize: "7.5px", letterSpacing: "0.05em", color: theme.faint }, METRIC_LABELS[metric].toUpperCase()),
      );
      const value = el(
        "span",
        { fontSize: "10.5px", fontVariantNumeric: "tabular-nums", color: theme.text },
        `${item.readings[metric].toFixed(1)}`,
      );
      value.setAttribute("data-element-id", `equip-${item.id}-${metric}`);
      cell.appendChild(value);
      readings.appendChild(cell);
    }
    card.appendChild(readings);

    const line = el("span", { fontSize: "8.5px", color: theme.muted }, item.line);
    line.setAttribute("data-element-id", `equip-${item.id}-line`);
    card.appendChild(line);

    equipmentGrid.appendChild(card);
  }
  equipmentPanel.appendChild(equipmentGrid);
  body.appendChild(equipmentPanel);

  // Right column
  const rightColumn = el("div", {
    flex: "1",
    display: "flex",
    flexDirection: "column",
    gap: "10px",
    minWidth: "0",
  });

  // Alarms
  const alarmPanel = el("div", {
    background: theme.panel,
    border: `1px solid ${theme.border}`,
    display: "flex",
    flexDirection: "column",
  });
  alarmPanel.setAttribute("data-element-id", "panel-alarms");
  alarmPanel.appendChild(panelTitle(`ACTIVE ALARMS \u00b7 ${scenario.alarms.length}`, theme));
  const alarmList = el("div", { display: "flex", flexDirection: "column", padding: "4px 8px 8px" });
  scenario.alarms.slice(0, 4).forEach((alarm, index) => {
    const row = el("div", {
      display: "flex",
      alignItems: "center",
      gap: "6px",
      padding: "3px 0",
      borderBottom: index < Math.min(scenario.alarms.length, 4) - 1 ? `1px solid ${theme.border}` : "none",
    });
    row.setAttribute("data-element-id", `alarm-${index}`);
    const severity = el(
      "span",
      {
        fontSize: "8px",
        fontWeight: "700",
        color: alarm.severity === "CRITICAL" ? theme.critical : theme.warning,
        minWidth: "46px",
      },
      alarm.severity,
    );
    severity.setAttribute("data-element-id", `alarm-${index}-severity`);
    row.appendChild(severity);
    const equipmentId = el(
      "span",
      { fontSize: "10px", fontFamily: "ui-monospace, monospace", fontWeight: "600" },
      alarm.equipmentId,
    );
    equipmentId.setAttribute("data-element-id", `alarm-${index}-equipment`);
    row.appendChild(equipmentId);
    const message = el("span", { fontSize: "9.5px", color: theme.muted, flex: "1" }, alarm.message);
    message.setAttribute("data-element-id", `alarm-${index}-message`);
    row.appendChild(message);
    alarmList.appendChild(row);
  });
  if (scenario.alarms.length === 0) {
    alarmList.appendChild(el("span", { fontSize: "10px", color: theme.faint }, "No active alarms"));
  }
  alarmPanel.appendChild(alarmList);
  rightColumn.appendChild(alarmPanel);

  // Maintenance
  const maintenancePanel = el("div", {
    background: theme.panel,
    border: `1px solid ${theme.border}`,
    display: "flex",
    flexDirection: "column",
  });
  maintenancePanel.setAttribute("data-element-id", "panel-maintenance");
  maintenancePanel.appendChild(panelTitle("MAINTENANCE QUEUE", theme));
  const maintenanceList = el("div", { display: "flex", flexDirection: "column", padding: "4px 8px 8px" });
  for (const [index, note] of scenario.maintenance.entries()) {
    const row = el("div", { display: "flex", alignItems: "center", gap: "6px", padding: "2px 0" });
    const equipmentId = el("span", { fontSize: "10px", fontFamily: "ui-monospace, monospace", fontWeight: "600" }, note.equipmentId);
    equipmentId.setAttribute("data-element-id", `maintenance-${index}-equipment`);
    row.appendChild(equipmentId);
    const noteText = el("span", { fontSize: "9.5px", color: theme.muted, flex: "1" }, note.note);
    noteText.setAttribute("data-element-id", `maintenance-${index}-note`);
    row.appendChild(noteText);
    row.appendChild(el("span", { fontSize: "9px", color: theme.faint }, `${note.dueInDays}d`));
    maintenanceList.appendChild(row);
  }
  maintenancePanel.appendChild(maintenanceList);
  rightColumn.appendChild(maintenancePanel);

  // Thresholds
  const thresholdPanel = el("div", {
    background: theme.panel,
    border: `1px solid ${theme.border}`,
    display: "flex",
    flexDirection: "column",
  });
  thresholdPanel.setAttribute("data-element-id", "panel-thresholds");
  thresholdPanel.appendChild(panelTitle("ALARM THRESHOLDS", theme));
  const thresholdGrid = el("div", {
    display: "grid",
    gridTemplateColumns: "repeat(5, minmax(0, 1fr))",
    gap: "4px 6px",
    padding: "6px 8px 8px",
  });
  // All five metrics are painted: the validator re-derives from the page, so a threshold
  // that is not painted is one it cannot read.
  for (const metric of METRICS) {
    const cell = el("div", { display: "flex", flexDirection: "column", gap: "1px" });
    cell.appendChild(
      el("span", { fontSize: "7.5px", letterSpacing: "0.05em", color: theme.faint }, METRIC_LABELS[metric].toUpperCase()),
    );
    const warning = el(
      "span",
      { fontSize: "9.5px", color: theme.warning, fontVariantNumeric: "tabular-nums" },
      `W ${scenario.thresholds[metric].warning.toFixed(1)}`,
    );
    warning.setAttribute("data-element-id", `threshold-${metric}-warning`);
    const critical = el(
      "span",
      { fontSize: "9.5px", color: theme.critical, fontVariantNumeric: "tabular-nums" },
      `C ${scenario.thresholds[metric].critical.toFixed(1)}`,
    );
    critical.setAttribute("data-element-id", `threshold-${metric}-critical`);
    cell.appendChild(warning);
    cell.appendChild(critical);
    thresholdGrid.appendChild(cell);
  }
  thresholdPanel.appendChild(thresholdGrid);
  rightColumn.appendChild(thresholdPanel);

  body.appendChild(rightColumn);
  root.appendChild(body);

  // -- charts ---------------------------------------------------------------
  const chartRow = el("div", { display: "flex", gap: "10px", height: "150px" });
  const chartKinds: Record<string, string> = {};
  const charts: Record<string, PaintedChart> = {};

  for (const metric of ["temperature", "pressure", "vibration"] as const) {
    const chartId = `chart-multi-${metric}`;
    const panel = el("div", {
      flex: "1",
      background: theme.panel,
      border: `1px solid ${theme.border}`,
      display: "flex",
      flexDirection: "column",
      minWidth: "0",
    });
    panel.setAttribute("data-element-id", chartId);
    panel.appendChild(panelTitle(`${METRIC_LABELS[metric].toUpperCase()} HISTORY (${METRIC_UNITS[metric]})`, theme));

    const plot = el("div", { flex: "1", padding: "4px 6px 6px", minHeight: "0" });
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("width", "100%");
    svg.setAttribute("height", "100%");
    svg.setAttribute("viewBox", "0 0 300 100");
    svg.setAttribute("preserveAspectRatio", "none");
    svg.style.display = "block";

    // Compute the y range from the painted series, then publish the mapping on the SVG.
    const allValues = scenario.equipment.flatMap((e) => scenario.history[e.id][metric] ?? []);
    const yMin = Math.min(...allValues);
    const yMax = Math.max(...allValues);
    const pad = (yMax - yMin) * 0.08 || 1;
    const lo = yMin - pad;
    const hi = yMax + pad;
    const plotTop = 4;
    const plotHeight = 92;

    svg.setAttribute("data-y-min", String(lo));
    svg.setAttribute("data-y-max", String(hi));
    svg.setAttribute("data-plot-top", String(plotTop));
    svg.setAttribute("data-plot-height", String(plotHeight));

    // Gridlines
    for (let i = 0; i <= 3; i += 1) {
      const y = plotTop + (plotHeight / 3) * i;
      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      line.setAttribute("x1", "0");
      line.setAttribute("x2", "300");
      line.setAttribute("y1", String(y));
      line.setAttribute("y2", String(y));
      line.setAttribute("stroke", theme.grid);
      line.setAttribute("stroke-width", "0.5");
      svg.appendChild(line);
    }

    const painted: PaintedChart = {
      series: {},
      axis: { yMin: lo, yMax: hi, plotTop, plotHeight },
    };

    scenario.equipment.forEach((item, index) => {
      const values = scenario.history[item.id][metric] ?? [];
      if (values.length < 2) return;
      const points = values.map((value, i) => {
        const x = (i / (values.length - 1)) * 300;
        const y = plotTop + plotHeight - ((value - lo) / (hi - lo)) * plotHeight;
        return { x, y };
      });
      const path = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
      path.setAttribute("points", points.map((p) => `${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(" "));
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", SERIES_COLOURS[index % SERIES_COLOURS.length]);
      path.setAttribute("stroke-width", "1.4");
      path.setAttribute("vector-effect", "non-scaling-stroke");
      svg.appendChild(path);
      painted.series[item.id] = points.map((p) => p.y);
    });

    plot.appendChild(svg);
    panel.appendChild(plot);

    // Legend, so a reader can map colour to equipment.
    const legend = el("div", {
      display: "flex",
      flexWrap: "wrap",
      gap: "2px 8px",
      padding: "0 6px 5px",
      fontSize: "7.5px",
      color: theme.muted,
    });
    scenario.equipment.forEach((item, index) => {
      const entry = el("span", { display: "inline-flex", alignItems: "center", gap: "3px" });
      entry.appendChild(
        el("span", {
          width: "6px",
          height: "6px",
          background: SERIES_COLOURS[index % SERIES_COLOURS.length],
          display: "inline-block",
        }),
      );
      entry.appendChild(document.createTextNode(item.id));
      legend.appendChild(entry);
    });
    panel.appendChild(legend);

    chartRow.appendChild(panel);
    chartKinds[chartId] = "line";
    charts[chartId] = painted;
  }
  root.appendChild(chartRow);

  // -- schematic + production ----------------------------------------------
  const bottomRow = el("div", { display: "flex", gap: "10px", height: "96px" });

  const schematicPanel = el("div", {
    flex: "1.4",
    background: theme.panel,
    border: `1px solid ${theme.border}`,
    display: "flex",
    flexDirection: "column",
    minWidth: "0",
  });
  schematicPanel.setAttribute("data-element-id", "schematic");
  schematicPanel.appendChild(panelTitle("PROCESS SCHEMATIC", theme));
  const schematicBody = el("div", {
    flex: "1",
    display: "flex",
    alignItems: "center",
    gap: "4px",
    padding: "4px 8px 8px",
    overflow: "hidden",
  });
  const ordered = [...scenario.equipment].sort((a, b) => a.schematicIndex - b.schematicIndex);
  ordered.forEach((item, index) => {
    const node = el(
      "div",
      {
        border: `1px solid ${statusColour(theme, item.status)}`,
        background: theme.panelAlt,
        padding: "3px 6px",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: "1px",
        flex: "0 0 auto",
      },
    );
    node.setAttribute("data-element-id", `schematic-node-${item.id}`);
    node.appendChild(
      el("span", { fontSize: "9.5px", fontFamily: "ui-monospace, monospace", fontWeight: "600" }, item.id),
    );
    node.appendChild(el("span", { fontSize: "7px", color: theme.faint }, item.type.split(" ")[0]));
    schematicBody.appendChild(node);
    if (index < ordered.length - 1) {
      schematicBody.appendChild(el("span", { color: theme.faint, fontSize: "10px" }, "\u2192"));
    }
  });
  schematicPanel.appendChild(schematicBody);
  bottomRow.appendChild(schematicPanel);

  const productionPanel = el("div", {
    flex: "1",
    background: theme.panel,
    border: `1px solid ${theme.border}`,
    display: "flex",
    flexDirection: "column",
    minWidth: "0",
  });
  productionPanel.setAttribute("data-element-id", "panel-production");
  productionPanel.appendChild(panelTitle("PRODUCTION SUMMARY", theme));
  const productionBody = el("div", { display: "flex", flexDirection: "column", padding: "4px 8px 8px" });
  const prodHead = el("div", {
    display: "grid",
    gridTemplateColumns: "1fr 1fr 1fr",
    gap: "4px",
    fontSize: "7.5px",
    letterSpacing: "0.05em",
    color: theme.faint,
    paddingBottom: "2px",
  });
  for (const label of ["LINE", "UNITS", "EFFICIENCY"]) prodHead.appendChild(el("span", {}, label));
  productionBody.appendChild(prodHead);
  for (const line of scenario.production) {
    const row = el("div", {
      display: "grid",
      gridTemplateColumns: "1fr 1fr 1fr",
      gap: "4px",
      fontSize: "9.5px",
      padding: "1px 0",
      fontVariantNumeric: "tabular-nums",
    });
    row.appendChild(el("span", { color: theme.text }, line.line));
    const slug = line.line.toLowerCase().replace(/ /g, "-");
    const units = el("span", { color: theme.muted }, line.unitsProduced.toLocaleString("en-US"));
    units.setAttribute("data-element-id", `production-${slug}-units`);
    row.appendChild(units);
    const efficiency = el("span", { color: theme.muted }, `${line.efficiencyPct.toFixed(1)}%`);
    efficiency.setAttribute("data-element-id", `production-${slug}-efficiency`);
    row.appendChild(efficiency);
    productionBody.appendChild(row);
  }
  productionPanel.appendChild(productionBody);
  bottomRow.appendChild(productionPanel);

  root.appendChild(bottomRow);

  // -- paint, then measure --------------------------------------------------
  host.appendChild(root);

  const manifest = measure(root, scenario, chartKinds, charts);

  host.removeChild(root);
  return manifest;
}

function panelTitle(text: string, theme: Record<string, string>): HTMLElement {
  return el(
    "div",
    {
      fontSize: "8.5px",
      letterSpacing: "0.08em",
      fontWeight: "600",
      color: theme.faint,
      padding: "5px 8px",
      borderBottom: `1px solid ${theme.border}`,
    },
    text,
  );
}

/**
 * Read back what was painted.
 *
 * Every element carrying `data-element-id` is measured against the dashboard root, so the
 * bounding boxes are normalized to the image the screenshot would contain. An element with
 * zero area, or one clipped outside the root, is recorded as not visible — which is exactly
 * the condition that should reject a task.
 */
function measure(
  root: HTMLElement,
  scenario: Scenario,
  chartKinds: Record<string, string>,
  charts: Record<string, PaintedChart>,
): RenderManifest {
  const rootRect = root.getBoundingClientRect();
  const elements = new Map<string, PaintedElement>();

  for (const node of root.querySelectorAll<HTMLElement>("[data-element-id]")) {
    const id = node.getAttribute("data-element-id")!;
    const rect = node.getBoundingClientRect();
    const x0 = (rect.left - rootRect.left) / rootRect.width;
    const y0 = (rect.top - rootRect.top) / rootRect.height;
    const x1 = (rect.right - rootRect.left) / rootRect.width;
    const y1 = (rect.bottom - rootRect.top) / rootRect.height;

    const insideRoot =
      rect.width > 0 &&
      rect.height > 0 &&
      x0 >= -0.001 &&
      y0 >= -0.001 &&
      x1 <= 1.001 &&
      y1 <= 1.001;

    elements.set(id, {
      bbox: [x0, y0, x1, y1],
      visible: insideRoot,
      text: node.textContent ?? "",
    });
  }

  return { scenarioId: scenario.scenarioId, elements, chartKinds, charts };
}

export { THEME_TOKENS, SERIES_COLOURS };
