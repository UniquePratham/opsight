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
  access: "public_demo" | "protected_test";
  answer?: string;
  trace?: string[];
  evidence?: EvidenceRegion[];
  imageSha256: string;
  seed?: number;
  /** From the research bundle: which split this task belongs to. */
  split?: string;
  /** From the research bundle: whether the task passed validation. */
  valid?: boolean;
  /** From the research bundle: the measured difficulty score. */
  difficultyScore?: number;
};

export type Scenario = {
  scenarioId: string;
  facility: string;
  area: string;
  layout: string;
  theme: string;
  complexity: string;
  resolution: string;
  protected: boolean;
  equipmentCount?: number;
  alarmCount?: number;
  anomalyCount?: number;
  timestamp?: string;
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
  requested: number;
  attempted: number;
  recorded: number;
  not_attempted: number;
  scorable: number;
  correct: number;
  accuracy: Rate;
  /** What the model actually received. Stamped by the adapter from its declaration. */
  input_mode?: string | null;
  experiment_kind?: string | null;
  /** Share of all attempts that produced a scorable answer. */
  coverage?: Rate;
  /** Correct answers as a share of all attempts, not just scorable ones. */
  exact_match_rate?: Rate;
  parse_rate?: Rate;
  abstention_rate?: Rate;
  timeout_rate?: Rate;
  provider_error_rate?: Rate;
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
  confusion?: Record<string, Record<string, number>>;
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
  benchmark: {benchmark_version: string; dataset_fingerprint: string; task_count: number; scenario_count: number; split_counts: Record<string, number>};
  activeRunId: string;
  frontier: {status: string; requested_tasks: number; raw_predictions: number; reason: string} | null;
  frontierRuns: Array<{
    label: string;
    run_id: string;
    model: string;
    model_id: string | null;
    provider: string;
    input_mode: string | null;
    experiment_kind: string | null;
    question_conditioned: boolean | null;
    requested: number;
    attempted: number;
    scorable: number;
    correct: number;
    accuracy: Rate;
    coverage: Rate;
    status_counts: Record<string, number>;
    latency: {n: number; mean_ms: number | null; median_ms: number | null; p95_ms: number | null};
    by_family: Record<string, Rate>;
    disclosure: string;
  }>;
  history: Array<{label: string; run_id: string; task_count: number; models: Array<{name: string; metrics: ModelMetrics}>}>;
  summary: Summary;
  tasks: Task[];
  scenarios: Scenario[];
  models: Model[];
  validation: Validation | null;
  mutations: Mutations | null;
  counterfactuals: Counterfactual[];
  generation: Generation | null;
  research: Research | null;
};

/**
 * The research bundle the pipeline writes.
 *
 * The site never computes a statistic itself: every figure here comes from
 * `reports/research/research.json`, so the site cannot disagree with the pipeline.
 */
export type Research = {
  dataset: {
    path: string;
    tasks: number;
    scenarios: number;
    families: Record<string, number>;
    difficulties: Record<string, number>;
    layouts: Record<string, number>;
    themes: Record<string, number>;
    resolutions: Record<string, number>;
    splits: Record<string, { tasks: number; scenarios: number; families: Record<string, number> }>;
  };
  validation: {
    tasks: number;
    valid: number;
    invalid: number;
    checks: string[];
    registry: Array<{id: string; name: string; description: string; inputs: string[]; criterion: string; version: string; implementation: string; test: string}>;
    check_summary: Record<string, Record<string, number>>;
    review_required: number;
    rejected_task_ids: string[];
    scoring_population: number;    results: Array<{
      task_id: string;
      valid: boolean;
      checks: string[];
      errors: string[];
      warnings: string[];
      review_required: boolean;
      executions: Array<{id: string; version: string; executed_at: string; result: string; issues: string[]}>;
    }>;
  };
  difficulty: Record<
    string,
    {
      score: number;
      label: string;
      panels: number;
      reasoning_steps: number;
      distractor_entities: number;
      margin: number;
      density: number;
    }
  >;
  models: Array<{
    model: string;
    metrics: ModelMetrics;
    errors: Record<string, number>;
  }>;
  comparisons: Array<{
    model_a: string;
    model_b: string;
    common_tasks: number;
    a_correct: number;
    b_correct: number;
    both_correct: number;
    both_wrong: number;
    a_only: number;
    b_only: number;
    mcnemar_chi2: number;
    mcnemar_p: number;
    difference: number;
    ci_low: number | null;
    ci_high: number | null;
    comparable: boolean;
  }>;
  comparable_groups: Record<string, string[]>;
  baselines?: {
    random_choice: { name: string; description: string; accuracy: Rate };
    most_common_option: { name: string; description: string; accuracy: Rate };
    position_distribution: {
      counts: Record<string, number>;
      shares: Record<string, number | null>;
      total: number;
      expected_share: number | null;
      chi2: number;
      degrees_of_freedom: number;
      uniform: boolean;
    };
  };
  counterfactuals: {
    statistics?: {
      total: number;
      answer_changing_requested: number;
      answer_changing_succeeded: number;
      answer_changing_rate: number | null;
      answer_invariant_requested: number;
      answer_invariant_succeeded: number;
      answer_invariant_rate: number | null;
      invalid: number;
      failed: number;
      exhausted: number;
      by_family: Record<string, Record<string, number>>;
    };
    cases?: Array<{
      task_id: string;
      template: string;
      family: string;
      kind: string;
      outcome: string;
      original_answer: string;
      counterfactual_answer: string;
      mutation: string;
      attempts: number;
      succeeded: boolean;
    }>;
  };
  review: {
    total_tasks: number;
    reviewed: number;
    coverage: number | null;
    approved: number;
    rejected: number;
    flagged: number;
    acceptance_rate: number | null;
    decisions: number;
  };
  flagged_review: {
    total_tasks: number;
    reviewed: number;
    coverage: number | null;
    approved: number;
    rejected: number;
    flagged: number;
    acceptance_rate: number | null;
    decisions: number;
  };
  manifest: {
    run_id: string;
    created_at: string;
    git_commit: string | null;
    python_version: string;
    platform: string;
    dependencies: Record<string, string>;
    dataset_fingerprint: string;
    task_count: number;
    seed: number | null;
    models: Array<{
      name: string;
      provider: string;
      input_mode: string | null;
      experiment_kind: string | null;
    }>;
  };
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
