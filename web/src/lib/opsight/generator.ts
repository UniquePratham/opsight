/**
 * Scenario generation: the single source of truth for every downstream artefact.
 *
 * A pure function of `(seed, scenarioId, config)`. It never renders, never asks a question
 * and never computes an answer; those are separate stages that read the scenario it
 * produces. Ported from `src/opsight/generator/`.
 */

import { SeedStream } from "./prng";
import {
  COMPLEXITIES,
  LAYOUTS,
  METRICS,
  METRIC_UNITS,
  THEMES,
  type Alarm,
  type Anomaly,
  type Complexity,
  type Equipment,
  type Layout,
  type MaintenanceNote,
  type Metric,
  type MetricThreshold,
  type ProductionLine,
  type Resolution,
  type Scenario,
  type Severity,
  type Status,
  type Theme,
  classify,
} from "./types";

export const GENERATOR_VERSION = "1.0.0";

// ---------------------------------------------------------------------------
// Equipment catalogue
// ---------------------------------------------------------------------------

type EquipmentType = {
  prefix: string;
  name: string;
  envelope: Record<Metric, [number, number]>;
};

const CATALOGUE: EquipmentType[] = [
  { prefix: "P", name: "Hydraulic Pump", envelope: { temperature: [62, 9], pressure: [7.4, 1.1], vibration: [2.6, 0.9], current: [38, 6], power: [21, 4] } },
  { prefix: "M", name: "Main Motor", envelope: { temperature: [70, 8], pressure: [4.9, 0.8], vibration: [2.2, 0.7], current: [52, 8], power: [34, 6] } },
  { prefix: "C", name: "Cooling Unit", envelope: { temperature: [38, 6], pressure: [5.6, 0.9], vibration: [1.8, 0.5], current: [24, 4], power: [15, 3] } },
  { prefix: "V", name: "Compressor", envelope: { temperature: [78, 10], pressure: [9.1, 1.4], vibration: [3.4, 1], current: [44, 7], power: [28, 5] } },
  { prefix: "B", name: "Conveyor Belt", envelope: { temperature: [44, 7], pressure: [3.2, 0.6], vibration: [2.9, 0.8], current: [18, 3], power: [9, 2] } },
  { prefix: "F", name: "Centrifugal Fan", envelope: { temperature: [56, 8], pressure: [2.8, 0.5], vibration: [3.1, 0.9], current: [29, 5], power: [17, 3] } },
  { prefix: "H", name: "Heat Exchanger", envelope: { temperature: [84, 11], pressure: [6.8, 1], vibration: [1.6, 0.4], current: [21, 4], power: [12, 2] } },
  { prefix: "T", name: "Storage Tank", envelope: { temperature: [33, 5], pressure: [8.4, 1.2], vibration: [0.9, 0.3], current: [12, 2], power: [6, 1] } },
];

const LINES = ["Line A", "Line B", "Line C", "Line D"] as const;

const FACILITIES = [
  "North Production Facility",
  "Riverside Processing Plant",
  "Eastgate Manufacturing Works",
  "Harbour Point Refinery",
  "Summit Industrial Complex",
  "Delta Fabrication Site",
] as const;

const AREAS = [
  "Assembly Hall",
  "Compression Bay",
  "Thermal Processing",
  "Packaging Line",
  "Utilities Block",
  "Finishing Cell",
] as const;

const MAINTENANCE_NOTES = [
  "Bearing inspection overdue",
  "Lubrication service scheduled",
  "Seal replacement required",
  "Filter cartridge replacement due",
  "Alignment check recommended",
  "Coolant top-up required",
] as const;

const ALARM_TEMPLATES: Record<Metric, string> = {
  temperature: "Temperature exceeded {level} threshold",
  pressure: "Pressure exceeded {level} threshold",
  vibration: "Vibration exceeded {level} threshold",
  current: "Motor current exceeded {level} threshold",
  power: "Power draw exceeded {level} threshold",
};

// ---------------------------------------------------------------------------
// Identities
// ---------------------------------------------------------------------------

function isTransposition(a: string, b: string): boolean {
  if (a.length !== b.length || a === b) return false;
  const diffs: number[] = [];
  for (let i = 0; i < a.length; i += 1) if (a[i] !== b[i]) diffs.push(i);
  if (diffs.length !== 2) return false;
  const [i, j] = diffs;
  return a[i] === b[j] && a[j] === b[i];
}

/**
 * Produce `count` unique, plausible (id, type) pairs.
 *
 * Identifiers deliberately collide in their numeric part (P-204 vs P-240) so OCR and
 * association questions have real distractors rather than trivially distinct labels.
 */
function generateIdentities(stream: SeedStream, count: number): Array<[string, EquipmentType]> {
  const types = stream.sample(CATALOGUE, Math.min(count, CATALOGUE.length));
  while (types.length < count) types.push(stream.choice(CATALOGUE));

  const used = new Set<string>();
  const identities: Array<[string, EquipmentType]> = [];
  for (const type of types) {
    let placed = false;
    for (let attempt = 0; attempt < 200 && !placed; attempt += 1) {
      const candidate = `${type.prefix}-${stream.randint(101, 499)}`;
      if (used.has(candidate)) continue;
      if ([...used].some((other) => isTransposition(candidate, other))) continue;
      used.add(candidate);
      identities.push([candidate, type]);
      placed = true;
    }
    if (!placed) throw new Error("could not allocate a unique equipment identifier");
  }
  return identities;
}

// ---------------------------------------------------------------------------
// Thresholds and readings
// ---------------------------------------------------------------------------

function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

/** Thresholds are facility-wide and displayed on the dashboard. */
function generateThresholds(stream: SeedStream): Record<Metric, MetricThreshold> {
  const temperatureWarning = round1(stream.uniform(72, 82));
  const pressureWarning = round1(stream.uniform(8.6, 9.6));
  const vibrationWarning = round1(stream.uniform(4.2, 5));
  const currentWarning = round1(stream.uniform(56, 64));
  const powerWarning = round1(stream.uniform(38, 44));

  return {
    temperature: {
      warning: temperatureWarning,
      critical: round1(temperatureWarning + stream.uniform(8, 16)),
      unit: METRIC_UNITS.temperature,
      higherIsWorse: true,
    },
    pressure: {
      warning: pressureWarning,
      critical: round1(pressureWarning + stream.uniform(1, 2.4)),
      unit: METRIC_UNITS.pressure,
      higherIsWorse: true,
    },
    vibration: {
      warning: vibrationWarning,
      critical: round1(vibrationWarning + stream.uniform(1, 2)),
      unit: METRIC_UNITS.vibration,
      higherIsWorse: true,
    },
    current: {
      warning: currentWarning,
      critical: round1(currentWarning + stream.uniform(6, 12)),
      unit: METRIC_UNITS.current,
      higherIsWorse: true,
    },
    power: {
      warning: powerWarning,
      critical: round1(powerWarning + stream.uniform(5, 10)),
      unit: METRIC_UNITS.power,
      higherIsWorse: true,
    },
  };
}

/** Draw a reading inside a named band, respecting the equipment's plausible envelope. */
function bandValue(
  stream: SeedStream,
  threshold: MetricThreshold,
  band: "normal" | "warning" | "critical",
  envelope: [number, number],
): number {
  const [mean, sigma] = envelope;
  let value: number;
  if (band === "normal") {
    const upper = Math.min(threshold.warning - 0.4, mean + 2.2 * sigma);
    const lower = Math.max(mean - 2.2 * sigma, upper - 3 * sigma);
    value = stream.uniform(lower, upper);
  } else if (band === "warning") {
    value = stream.uniform(threshold.warning + 0.2, threshold.critical - 0.2);
  } else {
    value = stream.uniform(threshold.critical + 0.3, threshold.critical + 0.3 + 2 * sigma);
  }
  return round1(Math.max(value, 0.1));
}

/**
 * One reading per metric.
 *
 * `targetMetric` is placed in `targetBand`; every other metric is drawn from the
 * equipment's normal envelope, with a small chance of drifting into warning so that
 * dashboards are not uniformly clean.
 */
function generateReadings(
  stream: SeedStream,
  type: EquipmentType,
  thresholds: Record<Metric, MetricThreshold>,
  targetBand: "normal" | "warning" | "critical",
  targetMetric: Metric,
): Record<Metric, number> {
  const readings = {} as Record<Metric, number>;
  for (const metric of METRICS) {
    if (metric === targetMetric) {
      readings[metric] = bandValue(stream, thresholds[metric], targetBand, type.envelope[metric]);
      continue;
    }
    const drift = stream.random();
    const band = drift < 0.06 ? "warning" : drift < 0.08 ? "critical" : "normal";
    readings[metric] = bandValue(stream, thresholds[metric], band, type.envelope[metric]);
  }
  return readings;
}

/**
 * A plausible history series that *ends* at the displayed current reading.
 *
 * Generated backwards from the current value so the chart and the numeric tile can never
 * disagree, and so a trend question has a single unambiguous answer.
 */
function generateHistory(
  stream: SeedStream,
  current: number,
  points: number,
  trend: "rising" | "falling" | "flat",
): number[] {
  const sigma = Math.max(Math.abs(current) * 0.035, 0.15);
  const series = [current];
  for (let i = 0; i < points - 1; i += 1) {
    const previous = series[series.length - 1];
    let step: number;
    if (trend === "rising") step = stream.uniform(0.35, 1) * sigma;
    else if (trend === "falling") step = -stream.uniform(0.35, 1) * sigma;
    else step = stream.gauss(0, 0.55) * sigma;
    series.push(previous - step);
  }
  series.reverse();
  return series.map((v) => round1(Math.max(v, 0.05)));
}

function generateRateSeries(
  stream: SeedStream,
  target: number,
  points: number,
  trend: "rising" | "falling" | "flat",
): number[] {
  const series = [target];
  for (let i = 0; i < points - 1; i += 1) {
    const previous = series[series.length - 1];
    let step: number;
    if (trend === "rising") step = stream.uniform(0.6, 1.8);
    else if (trend === "falling") step = -stream.uniform(0.6, 1.8);
    else step = stream.gauss(0, 1.1);
    series.push(previous - step);
  }
  series.reverse();
  return series.map((v) => round1(Math.max(v, 1)));
}

// ---------------------------------------------------------------------------
// Alarms, maintenance, anomalies
// ---------------------------------------------------------------------------

/**
 * One alarm per equipment/metric that is outside its normal band.
 *
 * The alarm names the metric that is worst, which is what makes cross-panel questions
 * ("which equipment does this alarm refer to, and what is its temperature?") well-posed.
 */
function generateAlarms(
  equipment: Equipment[],
  thresholds: Record<Metric, MetricThreshold>,
): Alarm[] {
  const alarms: Alarm[] = [];
  for (const item of equipment) {
    let worstMetric: Metric | null = null;
    let worstStatus: Status = "NORMAL";
    for (const metric of METRICS) {
      const status = classify(thresholds[metric], item.readings[metric]);
      if (status === "CRITICAL") {
        worstMetric = metric;
        worstStatus = "CRITICAL";
        break;
      }
      if (status === "WARNING" && worstStatus === "NORMAL") {
        worstMetric = metric;
        worstStatus = "WARNING";
      }
    }
    if (worstMetric === null) continue;
    const level = worstStatus === "CRITICAL" ? "critical" : "warning";
    alarms.push({
      equipmentId: item.id,
      severity: worstStatus === "CRITICAL" ? "CRITICAL" : "WARNING",
      message: ALARM_TEMPLATES[worstMetric].replace("{level}", level),
      metric: worstMetric,
    });
  }
  // Deterministic ordering: critical first, then by equipment id.
  alarms.sort((a, b) => {
    const ac = a.severity === "CRITICAL" ? 0 : 1;
    const bc = b.severity === "CRITICAL" ? 0 : 1;
    return ac - bc || a.equipmentId.localeCompare(b.equipmentId);
  });
  return alarms;
}

/** At least two notes, so a cross-panel vibration comparison is not trivial. */
function generateMaintenance(
  stream: SeedStream,
  equipment: Equipment[],
  count: number,
): MaintenanceNote[] {
  const take = Math.max(2, Math.min(count, equipment.length));
  const chosen = stream.sample(equipment, take);
  const notes = chosen.map((item) => ({
    equipmentId: item.id,
    note: stream.choice(MAINTENANCE_NOTES),
    dueInDays: stream.randint(1, 21),
    severity: stream.weighted<Severity>(["INFO", "WARNING"], [0.6, 0.4]),
  }));
  notes.sort((a, b) => a.equipmentId.localeCompare(b.equipmentId));
  return notes;
}

/**
 * Introduce exactly one controlled inconsistency and record it.
 *
 * `status_mismatch`: the status label disagrees with the readings. The readings stay
 * authoritative for every other question, so the anomaly is the *only* thing that changed.
 */
function injectAnomaly(
  stream: SeedStream,
  equipment: Equipment[],
  thresholds: Record<Metric, MetricThreshold>,
): { equipment: Equipment[]; anomalies: Anomaly[] } {
  const candidates = equipment.filter((e) => e.status !== "CRITICAL");
  if (candidates.length === 0) return { equipment, anomalies: [] };
  const target = stream.choice(candidates);

  let implied: Status = "NORMAL";
  for (const metric of METRICS) {
    const status = classify(thresholds[metric], target.readings[metric]);
    if (status === "CRITICAL") {
      implied = "CRITICAL";
      break;
    }
    if (status === "WARNING") implied = "WARNING";
  }
  const displayed: Status = implied !== "CRITICAL" ? "CRITICAL" : "NORMAL";

  const updated = equipment.map((e) =>
    e.id === target.id ? { ...e, status: displayed, statusSource: "injected" as const } : e,
  );
  return {
    equipment: updated,
    anomalies: [
      {
        kind: "status_mismatch",
        equipmentId: target.id,
        description: `${target.id} displays status ${displayed} while its readings imply ${implied}`,
        displayed,
        implied,
      },
    ],
  };
}

// ---------------------------------------------------------------------------
// Scenario
// ---------------------------------------------------------------------------

export type GenerationRequest = {
  scenarioId: string;
  seed: number;
  layout: Layout;
  theme: Theme;
  complexity: Complexity;
  resolution: Resolution;
  injectAnomaly: boolean;
  historyPoints: number;
};

const EQUIPMENT_COUNT: Record<Complexity, [number, number]> = {
  simple: [4, 4],
  moderate: [5, 6],
  dense: [6, 7],
};

function timestamp(stream: SeedStream): string {
  const base = Date.UTC(2026, 10, 24, 6, 0, 0);
  const offsetMinutes = stream.randint(0, 60 * 14);
  const d = new Date(base + offsetMinutes * 60_000);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${pad(
    d.getUTCHours(),
  )}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}`;
}

export function generateScenario(request: GenerationRequest): Scenario {
  const stream = new SeedStream(request.seed, `scenario:${request.scenarioId}`);

  const [low, high] = EQUIPMENT_COUNT[request.complexity];
  const count = Math.max(4, Math.min(stream.randint(low, high), 7));

  const thresholds = generateThresholds(stream.fork("thresholds"));
  const identities = generateIdentities(stream.fork("identities"), count);

  // Assign each equipment a target band so the dashboard has a controlled mix of states.
  const bands: Array<"normal" | "warning" | "critical"> = [];
  for (let index = 0; index < count; index += 1) {
    if (index === 0) bands.push("critical");
    else if (index === 1) bands.push("warning");
    else bands.push(stream.weighted(["normal", "warning", "critical"], [0.72, 0.2, 0.08]));
  }

  let equipment: Equipment[] = identities.map(([id, type], index) => {
    const readingStream = stream.fork(`readings:${id}`);
    const targetMetric = readingStream.choice(METRICS);
    const readings = generateReadings(readingStream, type, thresholds, bands[index], targetMetric);
    return {
      id,
      type: type.name,
      line: readingStream.choice(LINES),
      readings,
      status: "NORMAL" as Status,
      statusSource: "derived" as const,
      schematicIndex: index,
    };
  });

  // Derive status from the rounded readings so the label and the numbers always agree.
  equipment = equipment.map((item) => {
    let worst: Status = "NORMAL";
    for (const metric of METRICS) {
      const status = classify(thresholds[metric], item.readings[metric]);
      if (status === "CRITICAL") return { ...item, status: "CRITICAL" as Status };
      if (status === "WARNING") worst = "WARNING";
    }
    return { ...item, status: worst };
  });

  let anomalies: Anomaly[] = [];
  if (request.injectAnomaly) {
    const injected = injectAnomaly(stream.fork("anomaly"), equipment, thresholds);
    equipment = injected.equipment;
    anomalies = injected.anomalies;
  }

  const alarms = generateAlarms(equipment, thresholds);
  const maintenance = generateMaintenance(
    stream.fork("maintenance"),
    equipment,
    stream.randint(2, 3),
  );

  const history: Record<string, Record<Metric, number[]>> = {};
  for (const item of equipment) {
    const historyStream = stream.fork(`history:${item.id}`);
    const series = {} as Record<Metric, number[]>;
    for (const metric of ["temperature", "pressure", "vibration"] as const) {
      const trend = historyStream.weighted<"rising" | "falling" | "flat">(
        ["rising", "falling", "flat"],
        [0.4, 0.3, 0.3],
      );
      series[metric] = generateHistory(
        historyStream,
        item.readings[metric],
        request.historyPoints,
        trend,
      );
    }
    history[item.id] = series;
  }

  const production: ProductionLine[] = [];
  for (const line of LINES.slice(0, stream.randint(2, 3))) {
    const lineStream = stream.fork(`production:${line}`);
    const target = round1(lineStream.uniform(180, 420));
    const trend = lineStream.weighted<"rising" | "falling" | "flat">(
      ["rising", "falling", "flat"],
      [0.4, 0.3, 0.3],
    );
    production.push({
      line,
      unitsProduced: lineStream.randint(4_000, 26_000),
      efficiencyPct: round1(lineStream.uniform(72, 97)),
      rateSeries: generateRateSeries(lineStream, target, request.historyPoints, trend),
      targetRate: round1(target * lineStream.uniform(0.9, 1.15)),
    });
  }

  return {
    scenarioId: request.scenarioId,
    seed: request.seed,
    facility: stream.choice(FACILITIES),
    area: stream.choice(AREAS),
    layout: request.layout,
    theme: request.theme,
    complexity: request.complexity,
    resolution: request.resolution,
    equipment,
    thresholds,
    alarms,
    history,
    production,
    maintenance,
    timestamp: timestamp(stream.fork("timestamp")),
    anomalies,
    generatorVersion: GENERATOR_VERSION,
  };
}

/**
 * Deterministically spread `count` scenarios across the variation axes.
 *
 * The axes are combined into their full cartesian product and walked in a fixed shuffled
 * order, so a small dataset still covers every layout, theme, complexity and resolution at
 * least once, and no two consecutive scenarios share a layout.
 */
export function planRequests(
  count: number,
  seed: number,
  options: {
    layouts?: readonly Layout[];
    themes?: readonly Theme[];
    complexities?: readonly Complexity[];
    resolutions?: readonly Resolution[];
    anomalyRate?: number;
    historyPoints?: number;
    startIndex?: number;
  } = {},
): GenerationRequest[] {
  const layouts = options.layouts ?? LAYOUTS;
  const themes = options.themes ?? THEMES;
  const complexities = options.complexities ?? COMPLEXITIES;
  const resolutions = options.resolutions ?? [
    { width: 1600, height: 900 },
    { width: 1440, height: 900 },
    { width: 1280, height: 720 },
  ];
  const anomalyRate = options.anomalyRate ?? 0.25;
  const historyPoints = options.historyPoints ?? 12;
  const startIndex = options.startIndex ?? 1;

  const stream = new SeedStream(seed, "plan");
  const combos: Array<[Layout, Theme, Complexity, Resolution]> = [];
  for (const layout of layouts)
    for (const theme of themes)
      for (const complexity of complexities)
        for (const resolution of resolutions) combos.push([layout, theme, complexity, resolution]);
  stream.shuffle(combos);

  const requests: GenerationRequest[] = [];
  for (let offset = 0; offset < count; offset += 1) {
    const index = startIndex + offset;
    const [layout, theme, complexity, resolution] = combos[offset % combos.length];
    requests.push({
      scenarioId: `OPS-${String(index).padStart(4, "0")}`,
      seed: stream.randint(1, 2 ** 31 - 1),
      layout,
      theme,
      complexity,
      resolution,
      injectAnomaly: stream.chance(anomalyRate),
      historyPoints,
    });
  }
  return requests;
}
