/**
 * Domain types for the OpsSight pipeline.
 *
 * These mirror `src/opsight/schemas.py`. The central design rule is unchanged: a single
 * structured scenario drives rendering, question generation, reference-answer calculation
 * and validation, and nothing downstream may invent a value the scenario does not contain.
 *
 * Two views of a scenario exist:
 *
 *   Scenario      the authoritative ground truth, never shown to an evaluated model
 *   ScenarioView  a reduced projection containing only the facts a question may depend on
 *
 * Answer calculators run against the view, so running the same calculator over both views
 * is an independent check that the answer is actually visible in the image.
 */

export const METRICS = ["temperature", "pressure", "vibration", "current", "power"] as const;
export type Metric = (typeof METRICS)[number];

export const STATUSES = ["NORMAL", "WARNING", "CRITICAL"] as const;
export type Status = (typeof STATUSES)[number];

export const SEVERITIES = ["INFO", "WARNING", "CRITICAL"] as const;
export type Severity = (typeof SEVERITIES)[number];

export const LAYOUTS = [
  "grid",
  "sidebar",
  "multi_column",
  "equipment_centric",
  "alarm_focused",
  "chart_heavy",
] as const;
export type Layout = (typeof LAYOUTS)[number];

export const THEMES = ["dark", "light", "high_contrast", "compact"] as const;
export type Theme = (typeof THEMES)[number];

export const COMPLEXITIES = ["simple", "moderate", "dense"] as const;
export type Complexity = (typeof COMPLEXITIES)[number];

export const FAMILIES = [
  "ocr_identification",
  "threshold_reasoning",
  "chart_trend",
  "cross_panel",
  "spatial_layout",
  "anomaly_detection",
] as const;
export type Family = (typeof FAMILIES)[number];

export const DIFFICULTIES = ["easy", "medium", "hard"] as const;
export type Difficulty = (typeof DIFFICULTIES)[number];

export const METRIC_UNITS: Record<Metric, string> = {
  temperature: "\u00b0C",
  pressure: "bar",
  vibration: "mm/s",
  current: "A",
  power: "kW",
};

export const METRIC_LABELS: Record<Metric, string> = {
  temperature: "Temperature",
  pressure: "Pressure",
  vibration: "Vibration",
  current: "Current",
  power: "Power",
};

export const FAMILY_LABELS: Record<Family, string> = {
  ocr_identification: "OCR and identification",
  threshold_reasoning: "Threshold reasoning",
  chart_trend: "Chart and trend",
  cross_panel: "Cross-panel",
  spatial_layout: "Spatial layout",
  anomaly_detection: "Anomaly detection",
};

export type MetricThreshold = {
  warning: number;
  critical: number;
  unit: string;
  higherIsWorse: boolean;
};

export type Equipment = {
  id: string;
  type: string;
  line: string;
  readings: Record<Metric, number>;
  status: Status;
  statusSource: "derived" | "injected";
  schematicIndex: number;
};

export type Alarm = {
  equipmentId: string;
  severity: Severity;
  message: string;
  metric: Metric | null;
};

export type ProductionLine = {
  line: string;
  unitsProduced: number;
  efficiencyPct: number;
  rateSeries: number[];
  targetRate: number;
};

export type MaintenanceNote = {
  equipmentId: string;
  note: string;
  dueInDays: number;
  severity: Severity;
};

export type Anomaly = {
  kind: "status_mismatch" | "alarm_mismatch" | "trend_mismatch";
  equipmentId: string;
  description: string;
  displayed: string;
  implied: string;
};

export type Resolution = { width: number; height: number };

export type Scenario = {
  scenarioId: string;
  seed: number;
  facility: string;
  area: string;
  layout: Layout;
  theme: Theme;
  complexity: Complexity;
  resolution: Resolution;
  equipment: Equipment[];
  thresholds: Record<Metric, MetricThreshold>;
  alarms: Alarm[];
  history: Record<string, Record<Metric, number[]>>;
  production: ProductionLine[];
  maintenance: MaintenanceNote[];
  timestamp: string;
  anomalies: Anomaly[];
  generatorVersion: string;
};

/** The only facts a question may depend on. */
export type ScenarioView = {
  equipment: Equipment[];
  thresholds: Record<Metric, MetricThreshold>;
  alarms: Alarm[];
  history: Record<string, Record<Metric, number[]>>;
  production: ProductionLine[];
  maintenance: MaintenanceNote[];
  anomalies: Anomaly[];
  schematicOrder: string[];
};

export type EvidenceSpec = { elementId: string; description: string };

export type EvidenceRegion = EvidenceSpec & {
  bboxNormalized: [number, number, number, number];
};

export type Task = {
  taskId: string;
  scenarioId: string;
  family: Family;
  template: string;
  question: string;
  options: string[];
  difficulty: Difficulty;
  layout: Layout;
  theme: Theme;
  complexity: Complexity;
  resolution: Resolution;
  requiresCrossPanel: boolean;
};

export type GroundTruth = {
  taskId: string;
  scenarioId: string;
  correctAnswer: string;
  calculationTrace: string[];
  difficulty: Difficulty;
  family: Family;
  template: string;
  validated: boolean;
  validationNotes: string[];
};

export type TaskPackage = {
  task: Task;
  groundTruth: GroundTruth;
  evidence: EvidenceRegion[];
  seed: number;
  configHash: string;
  timestamp: string;
};

// ---------------------------------------------------------------------------
// Derived helpers
// ---------------------------------------------------------------------------

export function classify(threshold: MetricThreshold, value: number): Status {
  if (threshold.higherIsWorse) {
    if (value >= threshold.critical) return "CRITICAL";
    if (value >= threshold.warning) return "WARNING";
    return "NORMAL";
  }
  if (value <= threshold.critical) return "CRITICAL";
  if (value <= threshold.warning) return "WARNING";
  return "NORMAL";
}

/** Status implied purely by the readings and the displayed thresholds. */
export function impliedStatus(
  equipment: Equipment,
  thresholds: Record<Metric, MetricThreshold>,
): Status {
  let worst: Status = "NORMAL";
  for (const metric of METRICS) {
    const status = classify(thresholds[metric], equipment.readings[metric]);
    if (status === "CRITICAL") return "CRITICAL";
    if (status === "WARNING") worst = "WARNING";
  }
  return worst;
}

export function scenarioView(scenario: Scenario): ScenarioView {
  return {
    equipment: scenario.equipment,
    thresholds: scenario.thresholds,
    alarms: scenario.alarms,
    history: scenario.history,
    production: scenario.production,
    maintenance: scenario.maintenance,
    anomalies: scenario.anomalies,
    schematicOrder: [...scenario.equipment]
      .sort((a, b) => a.schematicIndex - b.schematicIndex)
      .map((e) => e.id),
  };
}

export function byId(view: ScenarioView, equipmentId: string): Equipment {
  const found = view.equipment.find((e) => e.id === equipmentId);
  if (!found) throw new Error(`unknown equipment ${equipmentId}`);
  return found;
}

/** A short, stable hash of the render configuration. */
export function configHash(scenario: Scenario): string {
  const payload = `${scenario.layout}|${scenario.theme}|${scenario.complexity}|${scenario.resolution.width}x${scenario.resolution.height}`;
  let h1 = 0x811c9dc5;
  for (let i = 0; i < payload.length; i += 1) {
    h1 ^= payload.charCodeAt(i);
    h1 = Math.imul(h1, 0x01000193);
  }
  return (h1 >>> 0).toString(16).padStart(8, "0");
}
