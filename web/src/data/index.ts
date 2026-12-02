import raw from "./dataset.json";

export type EvidenceRegion = {
  elementId: string;
  description: string;
  bbox: [number, number, number, number];
};

export type Task = {
  taskId: string;
  scenarioId: string;
  family: string;
  template: string;
  question: string;
  options: string[];
  difficulty: string;
  layout: string;
  theme: string;
  complexity: string;
  resolution: string;
  crossPanel: boolean;
  answer: string;
  trace: string[];
  evidence: EvidenceRegion[];
  imageSha256: string;
  seed: number;
};

export type Scenario = {
  scenarioId: string;
  facility: string;
  area: string;
  layout: string;
  theme: string;
  complexity: string;
  resolution: string;
  equipmentCount: number;
  alarmCount: number;
  anomalyCount: number;
  timestamp: string;
};

export type Rate = {
  value: number | null;
  successes: number;
  n: number;
  ci_low: number | null;
  ci_high: number | null;
};

export type ModelMetrics = {
  model: string;
  total_tasks: number;
  scorable: number;
  correct: number;
  accuracy: Rate;
  status_counts: Record<string, number>;
  invalid_output_rate: Rate;
  failure_rate: Rate;
  unsupported_rate: Rate;
  latency: { n: number; mean_ms: number | null; median_ms: number | null; p95_ms: number | null };
  cost: { n: number; total_usd: number | null; mean_usd: number | null };
  by_family: Record<string, Rate>;
  by_difficulty: Record<string, Rate>;
  by_layout: Record<string, Rate>;
  by_resolution: Record<string, Rate>;
  by_complexity: Record<string, Rate>;
  by_cross_panel: Record<string, Rate>;
  confusion: Record<string, Record<string, number>>;
};

export type Model = {
  name: string;
  provider: string;
  modelId: string | null;
  questionConditioned: boolean;
  notes: string;
  skipped: boolean;
  skipReason: string | null;
  metrics: ModelMetrics;
};

export type Validation = {
  tasks: number;
  valid: number;
  invalid: number;
  issues: Record<string, number>;
};

export type Mutations = {
  total: number;
  detected: number;
  survived: number;
  coverage: number | null;
  survivors: string[];
};

export type Counterfactual = {
  task_id: string;
  template: string;
  original_answer: string;
  counterfactual_answer: string;
  changed: boolean;
  mutation: string;
};

export type Generation = {
  requested: number;
  scenarios: number;
  tasks: number;
  valid_tasks: number;
  invalid_tasks: number;
  render_failures: number;
  rejected_templates: Record<string, number>;
  family_counts: Record<string, number>;
  layout_counts: Record<string, number>;
  theme_counts: Record<string, number>;
  resolution_counts: Record<string, number>;
  difficulty_counts: Record<string, number>;
  validation_issues: Record<string, number>;
  duration_s: number;
};

export type Summary = {
  taskCount: number;
  scenarioCount: number;
  families: Record<string, number>;
  difficulties: Record<string, number>;
  layouts: Record<string, number>;
  themes: Record<string, number>;
  resolutions: Record<string, number>;
  crossPanel: number;
  singlePanel: number;
  generatedAt: string;
};

export type Dataset = {
  summary: Summary;
  tasks: Task[];
  scenarios: Scenario[];
  models: Model[];
  validation: Validation | null;
  mutations: Mutations | null;
  counterfactuals: Counterfactual[];
  generation: Generation | null;
};

export const dataset = raw as unknown as Dataset;

export const FAMILY_LABELS: Record<string, string> = {
  ocr_identification: "OCR and identification",
  threshold_reasoning: "Threshold reasoning",
  chart_trend: "Chart and trend",
  cross_panel: "Cross-panel",
  spatial_layout: "Spatial layout",
  anomaly_detection: "Anomaly detection",
};

export const FAMILY_SHORT: Record<string, string> = {
  ocr_identification: "OCR",
  threshold_reasoning: "Threshold",
  chart_trend: "Chart",
  cross_panel: "Cross-panel",
  spatial_layout: "Spatial",
  anomaly_detection: "Anomaly",
};

export function familyLabel(family: string): string {
  return FAMILY_LABELS[family] ?? family;
}

export function familyShort(family: string): string {
  return FAMILY_SHORT[family] ?? family;
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "n/a";
  return `${(value * 100).toFixed(digits)}%`;
}

export function formatInterval(rate: Rate): string {
  if (rate.ci_low === null || rate.ci_high === null) return "";
  return `${Math.round(rate.ci_low * 100)}\u2013${Math.round(rate.ci_high * 100)}%`;
}

export function formatMs(value: number | null | undefined): string {
  if (value === null || value === undefined) return "n/a";
  return `${Math.round(value).toLocaleString("en-US")} ms`;
}

export function taskImage(task: Task): string {
  return `/tasks/${task.taskId}.png`;
}

export function scenarioImage(scenario: Scenario): string {
  return `/scenarios/${scenario.scenarioId}.png`;
}
