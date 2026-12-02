/**
 * Question templates.
 *
 * A template declares what it needs, how to phrase the question, how to compute the answer,
 * how to build distractors and which evidence it depends on. The factory tries templates in
 * order and *rejects* any that cannot produce a well-posed question for the scenario, so a
 * scenario with no anomaly simply yields no anomaly questions rather than a broken one.
 *
 * Ported from `src/opsight/questions/templates.py`. All 19 templates are present.
 */

import * as oracle from "./oracle";
import { equipmentDistractors, numericDistractors } from "./distractors";
import type { SeedStream } from "./prng";
import {
  METRICS,
  type Difficulty,
  type EvidenceSpec,
  type Family,
  type Metric,
  type ScenarioView,
} from "./types";

/** Raised when a template cannot produce a well-posed question for this scenario. */
export class TemplateRejected extends Error {
  constructor(message: string) {
    super(message);
    this.name = "TemplateRejected";
  }
}

export type TemplateContext = {
  view: ScenarioView;
  stream: SeedStream;
  scenarioId: string;
  taskIndex: number;
  /** Element IDs actually painted by this dashboard's layout. */
  renderedElements: Set<string>;
  /** Chart element ID -> chart kind ("line" or "bar"). */
  renderedChartKinds: Record<string, string>;
};

export type TemplateOutput = {
  question: string;
  correctAnswer: string;
  distractors: string[];
  trace: string[];
  evidence: EvidenceSpec[];
  difficulty: Difficulty;
  requiresCrossPanel: boolean;
};

export type QuestionTemplate = {
  name: string;
  family: Family;
  difficulty: Difficulty;
  requiresCrossPanel: boolean;
  description: string;
  build: (context: TemplateContext) => TemplateOutput;
};

function requireRendered(context: TemplateContext, elementId: string): void {
  if (context.renderedElements.size > 0 && !context.renderedElements.has(elementId)) {
    throw new TemplateRejected(`layout does not render ${elementId}`);
  }
}

function metricPhrase(metric: Metric): string {
  return metric;
}

function pickMetric(stream: SeedStream, allowed: readonly Metric[] = METRICS): Metric {
  return stream.choice(allowed);
}

const PRIMARY_METRICS: readonly Metric[] = ["temperature", "pressure", "vibration"];

function hasCriticalAlarm(view: ScenarioView): boolean {
  return view.alarms.some((a) => a.severity === "CRITICAL");
}

// ---------------------------------------------------------------------------
// Family A: OCR and equipment identification
// ---------------------------------------------------------------------------

function buildHighestMetric(context: TemplateContext): TemplateOutput {
  const metric = pickMetric(context.stream, PRIMARY_METRICS);
  const answer = oracle.highestMetricEquipment(context.view, metric);
  return {
    question: `Which equipment identifier shows the highest ${metricPhrase(metric)} reading?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: context.view.equipment.map((e) => ({
      elementId: `equip-${e.id}-${metric}`,
      description: `${e.id} ${metricPhrase(metric)} reading`,
    })),
    difficulty: "easy",
    requiresCrossPanel: false,
  };
}

function buildExactReading(context: TemplateContext): TemplateOutput {
  const metric = pickMetric(context.stream, PRIMARY_METRICS);
  const target = context.stream.choice(context.view.equipment);
  const answer = oracle.exactReading(context.view, target.id, metric);
  return {
    question: `What is the exact displayed ${metricPhrase(metric)} for ${target.id}? Answer in ${context.view.thresholds[metric].unit}.`,
    correctAnswer: answer.value,
    distractors: numericDistractors(
      context.view,
      context.stream,
      metric,
      target.readings[metric],
      3,
    ),
    trace: answer.trace,
    evidence: [
      {
        elementId: `equip-${target.id}-${metric}`,
        description: `${target.id} ${metricPhrase(metric)} reading`,
      },
    ],
    difficulty: "easy",
    requiresCrossPanel: false,
  };
}

function buildAlarmEquipment(context: TemplateContext): TemplateOutput {
  if (!hasCriticalAlarm(context.view)) throw new TemplateRejected("no critical alarm");
  const answer = oracle.alarmEquipment(context.view, "CRITICAL");
  return {
    question: "Which equipment identifier is named in the critical alarm?",
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      { elementId: "alarm-0-equipment", description: "Equipment named in the critical alarm" },
      { elementId: "panel-alarms", description: "Alarm panel" },
    ],
    difficulty: "easy",
    requiresCrossPanel: false,
  };
}

// ---------------------------------------------------------------------------
// Family B: threshold and status reasoning
// ---------------------------------------------------------------------------

function buildExceedsCritical(context: TemplateContext): TemplateOutput {
  const metric = pickMetric(context.stream, PRIMARY_METRICS);
  const answer = oracle.exceedsCritical(context.view, metric);
  return {
    question: `Using the displayed alarm thresholds, which equipment is at or above the critical ${metricPhrase(metric)} threshold?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      {
        elementId: `threshold-${metric}-critical`,
        description: `Critical ${metricPhrase(metric)} threshold`,
      },
      ...context.view.equipment.map((e) => ({
        elementId: `equip-${e.id}-${metric}`,
        description: `${e.id} ${metricPhrase(metric)} reading`,
      })),
    ],
    difficulty: "medium",
    requiresCrossPanel: false,
  };
}

function buildWarningBand(context: TemplateContext): TemplateOutput {
  const metric = pickMetric(context.stream, PRIMARY_METRICS);
  const answer = oracle.inWarningBand(context.view, metric);
  return {
    question: `Which equipment is above its warning ${metricPhrase(metric)} threshold but below its critical threshold?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      {
        elementId: `threshold-${metric}-warning`,
        description: `Warning ${metricPhrase(metric)} threshold`,
      },
      {
        elementId: `threshold-${metric}-critical`,
        description: `Critical ${metricPhrase(metric)} threshold`,
      },
      ...context.view.equipment.map((e) => ({
        elementId: `equip-${e.id}-${metric}`,
        description: `${e.id} ${metricPhrase(metric)} reading`,
      })),
    ],
    difficulty: "hard",
    requiresCrossPanel: false,
  };
}

function buildStatusInconsistent(context: TemplateContext): TemplateOutput {
  const answer = oracle.statusInconsistent(context.view);
  return {
    question:
      "Which equipment displays a status label that is inconsistent with its own readings and the displayed thresholds?",
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      { elementId: `equip-${answer.value}-status`, description: "Displayed status label" },
      ...PRIMARY_METRICS.map((metric) => ({
        elementId: `equip-${answer.value}-${metric}`,
        description: `${answer.value} ${metricPhrase(metric)} reading`,
      })),
      { elementId: "panel-thresholds", description: "Alarm threshold table" },
    ],
    difficulty: "hard",
    requiresCrossPanel: false,
  };
}

// ---------------------------------------------------------------------------
// Family C: chart and trend
// ---------------------------------------------------------------------------

function buildLargestTrend(context: TemplateContext): TemplateOutput {
  const metric = pickMetric(context.stream, PRIMARY_METRICS);
  const chartId = `chart-multi-${metric}`;
  requireRendered(context, chartId);
  // A bar chart plots one value per machine, so a trend question needs a line chart.
  if (context.renderedChartKinds[chartId] === "bar") {
    throw new TemplateRejected(`${chartId} is a bar chart, not a trend`);
  }
  const answer = oracle.largestTrendChange(context.view, metric);
  return {
    question: `In the ${metricPhrase(metric)} history chart, which equipment shows the largest increase from the first plotted point to the last?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [{ elementId: chartId, description: `${metric} history chart` }],
    difficulty: "hard",
    requiresCrossPanel: false,
  };
}

function buildHighestChartCurrent(context: TemplateContext): TemplateOutput {
  const metric = pickMetric(context.stream, PRIMARY_METRICS);
  const chartId = `chart-multi-${metric}`;
  requireRendered(context, chartId);
  const answer = oracle.highestChartCurrent(context.view, metric);
  return {
    question: `In the ${metricPhrase(metric)} history chart, which equipment has the highest current value at the rightmost plotted point?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [{ elementId: chartId, description: `${metric} history chart` }],
    difficulty: "medium",
    requiresCrossPanel: false,
  };
}

function buildDecreasingSeries(context: TemplateContext): TemplateOutput {
  const metric = pickMetric(context.stream, PRIMARY_METRICS);
  const chartId = `chart-multi-${metric}`;
  requireRendered(context, chartId);
  const answer = oracle.decreasingSeries(context.view, metric);
  return {
    question: `In the ${metricPhrase(metric)} history chart, which equipment's series is decreasing across the plotted window?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [{ elementId: chartId, description: `${metric} history chart` }],
    difficulty: "medium",
    requiresCrossPanel: false,
  };
}

function buildProductionLeader(context: TemplateContext): TemplateOutput {
  const answer = oracle.productionLeader(context.view);
  const lines = context.view.production.filter((p) => p.line !== answer.value).map((p) => p.line);
  if (lines.length < 3) throw new TemplateRejected("not enough production lines for distractors");
  return {
    question: "Which production line has produced the highest number of units?",
    correctAnswer: answer.value,
    distractors: context.stream.sample(lines, 3),
    trace: answer.trace,
    evidence: [{ elementId: "panel-production", description: "Production summary table" }],
    difficulty: "easy",
    requiresCrossPanel: false,
  };
}

// ---------------------------------------------------------------------------
// Family D: cross-panel relationship
// ---------------------------------------------------------------------------

function buildAlarmTemperature(context: TemplateContext): TemplateOutput {
  if (!hasCriticalAlarm(context.view)) throw new TemplateRejected("no critical alarm");
  const answer = oracle.alarmEquipmentTemperature(context.view, "CRITICAL");
  const equipmentId = oracle.alarmEquipment(context.view, "CRITICAL").value;
  const temperature = context.view.equipment.find((e) => e.id === equipmentId)!.readings.temperature;
  return {
    question:
      "The critical alarm names one piece of equipment. What is that equipment's current temperature in \u00b0C?",
    correctAnswer: answer.value,
    distractors: numericDistractors(context.view, context.stream, "temperature", temperature, 3),
    trace: answer.trace,
    evidence: [
      { elementId: "alarm-0-equipment", description: "Equipment named in the critical alarm" },
      {
        elementId: `equip-${equipmentId}-temperature`,
        description: `${equipmentId} temperature reading`,
      },
    ],
    difficulty: "hard",
    requiresCrossPanel: true,
  };
}

function buildVibrationWithMaintenance(context: TemplateContext): TemplateOutput {
  const answer = oracle.highestVibrationWithMaintenance(context.view);
  return {
    question:
      "Which equipment appears in the maintenance queue and also has the highest vibration reading?",
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      { elementId: "panel-maintenance", description: "Maintenance queue" },
      ...context.view.equipment.map((e) => ({
        elementId: `equip-${e.id}-vibration`,
        description: `${e.id} vibration reading`,
      })),
    ],
    difficulty: "hard",
    requiresCrossPanel: true,
  };
}

function buildAlarmLine(context: TemplateContext): TemplateOutput {
  if (!hasCriticalAlarm(context.view)) throw new TemplateRejected("no critical alarm");
  const answer = oracle.alarmLine(context.view, "CRITICAL");
  const equipmentId = oracle.alarmEquipment(context.view, "CRITICAL").value;
  const lines = [...new Set(context.view.equipment.map((e) => e.line))].filter(
    (line) => line !== answer.value,
  );
  if (lines.length < 3) throw new TemplateRejected("not enough distinct production lines");
  return {
    question: "The equipment named in the critical alarm belongs to which production line?",
    correctAnswer: answer.value,
    distractors: context.stream.sample(lines, 3),
    trace: answer.trace,
    evidence: [
      { elementId: "alarm-0-equipment", description: "Equipment named in the critical alarm" },
      { elementId: `equip-${equipmentId}-line`, description: `${equipmentId} production line` },
    ],
    difficulty: "hard",
    requiresCrossPanel: true,
  };
}

// ---------------------------------------------------------------------------
// Family E: spatial and layout
// ---------------------------------------------------------------------------

function buildSchematicNeighbour(context: TemplateContext): TemplateOutput {
  const order = context.view.schematicOrder;
  if (order.length < 4) throw new TemplateRejected("schematic too short");
  const index = context.stream.randint(1, order.length - 1);
  const equipmentId = order[index];
  const answer = oracle.schematicNeighbour(context.view, equipmentId, "before");
  return {
    question: `In the process schematic, which equipment appears immediately before ${equipmentId}?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      { elementId: "schematic", description: "Process schematic" },
      { elementId: `schematic-node-${equipmentId}`, description: `${equipmentId} node` },
      { elementId: `schematic-node-${answer.value}`, description: `${answer.value} node` },
    ],
    difficulty: "medium",
    requiresCrossPanel: false,
  };
}

function buildSchematicPosition(context: TemplateContext): TemplateOutput {
  const order = context.view.schematicOrder;
  if (order.length < 4) throw new TemplateRejected("schematic too short");
  const position = context.stream.randint(2, Math.min(4, order.length));
  const answer = oracle.schematicPosition(context.view, position);
  return {
    question: `Which equipment occupies position ${position} in the process schematic, counting from the left?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      { elementId: "schematic", description: "Process schematic" },
      { elementId: `schematic-node-${answer.value}`, description: `${answer.value} node` },
    ],
    difficulty: "medium",
    requiresCrossPanel: false,
  };
}

function buildBetween(context: TemplateContext): TemplateOutput {
  const order = context.view.schematicOrder;
  if (order.length < 5) throw new TemplateRejected("schematic too short for a between question");
  const start = context.stream.randint(0, order.length - 3);
  const left = order[start];
  const right = order[start + 2];
  const answer = oracle.betweenEquipment(context.view, left, right);
  return {
    question: `In the process schematic, which equipment appears between ${left} and ${right}?`,
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      { elementId: "schematic", description: "Process schematic" },
      { elementId: `schematic-node-${left}`, description: `${left} node` },
      { elementId: `schematic-node-${answer.value}`, description: `${answer.value} node` },
      { elementId: `schematic-node-${right}`, description: `${right} node` },
    ],
    difficulty: "hard",
    requiresCrossPanel: false,
  };
}

// ---------------------------------------------------------------------------
// Family F: anomaly detection
// ---------------------------------------------------------------------------

function buildAnomalyEquipment(context: TemplateContext): TemplateOutput {
  const answer = oracle.anomalyEquipment(context.view);
  return {
    question:
      "One equipment item displays a status label that contradicts its own readings. Which equipment is it?",
    correctAnswer: answer.value,
    distractors: equipmentDistractors(context.view, context.stream, answer.value, 3),
    trace: answer.trace,
    evidence: [
      { elementId: `equip-${answer.value}-status`, description: "Displayed status label" },
      { elementId: "panel-thresholds", description: "Alarm threshold table" },
    ],
    difficulty: "hard",
    requiresCrossPanel: false,
  };
}

function buildAnomalyDisplayed(context: TemplateContext): TemplateOutput {
  const answer = oracle.anomalyDisplayedStatus(context.view);
  const equipmentId = oracle.anomalyEquipment(context.view).value;
  return {
    question:
      "For the equipment whose status label contradicts its readings, what status is actually displayed?",
    correctAnswer: answer.value,
    distractors: ["NORMAL", "WARNING", "CRITICAL"].filter((s) => s !== answer.value),
    trace: answer.trace,
    evidence: [
      { elementId: `equip-${equipmentId}-status`, description: "Displayed status label" },
    ],
    difficulty: "medium",
    requiresCrossPanel: false,
  };
}

function buildAnomalyImplied(context: TemplateContext): TemplateOutput {
  const answer = oracle.anomalyImpliedStatus(context.view);
  const equipmentId = oracle.anomalyEquipment(context.view).value;
  return {
    question:
      "For the equipment whose status label contradicts its readings, what status do its readings and the displayed thresholds imply?",
    correctAnswer: answer.value,
    distractors: ["NORMAL", "WARNING", "CRITICAL"].filter((s) => s !== answer.value),
    trace: answer.trace,
    evidence: [
      { elementId: `equip-${equipmentId}-status`, description: "Displayed status label" },
      { elementId: "panel-thresholds", description: "Alarm threshold table" },
    ],
    difficulty: "hard",
    requiresCrossPanel: false,
  };
}

// ---------------------------------------------------------------------------
// Registry
// ---------------------------------------------------------------------------

export const TEMPLATES: QuestionTemplate[] = [
  { name: "highest_metric", family: "ocr_identification", difficulty: "easy", requiresCrossPanel: false, description: "Read every reading and find the maximum.", build: buildHighestMetric },
  { name: "exact_reading", family: "ocr_identification", difficulty: "easy", requiresCrossPanel: false, description: "Read one exact numeric value.", build: buildExactReading },
  { name: "alarm_equipment", family: "ocr_identification", difficulty: "easy", requiresCrossPanel: false, description: "Read the equipment named in an alarm.", build: buildAlarmEquipment },
  { name: "exceeds_critical", family: "threshold_reasoning", difficulty: "medium", requiresCrossPanel: false, description: "Compare readings against the displayed critical threshold.", build: buildExceedsCritical },
  { name: "warning_band", family: "threshold_reasoning", difficulty: "hard", requiresCrossPanel: false, description: "Find the reading inside the warning band.", build: buildWarningBand },
  { name: "status_inconsistent", family: "threshold_reasoning", difficulty: "hard", requiresCrossPanel: false, description: "Detect a status label that contradicts its readings.", build: buildStatusInconsistent },
  { name: "largest_trend", family: "chart_trend", difficulty: "hard", requiresCrossPanel: false, description: "Compare first and last points of each charted series.", build: buildLargestTrend },
  { name: "highest_chart_current", family: "chart_trend", difficulty: "medium", requiresCrossPanel: false, description: "Read the rightmost point of each charted series.", build: buildHighestChartCurrent },
  { name: "decreasing_series", family: "chart_trend", difficulty: "medium", requiresCrossPanel: false, description: "Identify the falling series.", build: buildDecreasingSeries },
  { name: "production_leader", family: "chart_trend", difficulty: "easy", requiresCrossPanel: false, description: "Read the production summary table.", build: buildProductionLeader },
  { name: "alarm_temperature", family: "cross_panel", difficulty: "hard", requiresCrossPanel: true, description: "Join the alarm panel to the equipment panel.", build: buildAlarmTemperature },
  { name: "vibration_with_maintenance", family: "cross_panel", difficulty: "hard", requiresCrossPanel: true, description: "Intersect the maintenance queue with the equipment panel.", build: buildVibrationWithMaintenance },
  { name: "alarm_line", family: "cross_panel", difficulty: "hard", requiresCrossPanel: true, description: "Join the alarm panel to the equipment panel to find a line.", build: buildAlarmLine },
  { name: "schematic_neighbour", family: "spatial_layout", difficulty: "medium", requiresCrossPanel: false, description: "Read adjacency in the process schematic.", build: buildSchematicNeighbour },
  { name: "schematic_position", family: "spatial_layout", difficulty: "medium", requiresCrossPanel: false, description: "Read ordinal position in the process schematic.", build: buildSchematicPosition },
  { name: "between_equipment", family: "spatial_layout", difficulty: "hard", requiresCrossPanel: false, description: "Find the node between two named nodes.", build: buildBetween },
  { name: "anomaly_equipment", family: "anomaly_detection", difficulty: "hard", requiresCrossPanel: false, description: "Locate the injected inconsistency.", build: buildAnomalyEquipment },
  { name: "anomaly_displayed", family: "anomaly_detection", difficulty: "medium", requiresCrossPanel: false, description: "Read the displayed status of the inconsistent item.", build: buildAnomalyDisplayed },
  { name: "anomaly_implied", family: "anomaly_detection", difficulty: "hard", requiresCrossPanel: false, description: "Derive the status the readings imply.", build: buildAnomalyImplied },
];

export const TEMPLATES_BY_FAMILY: Record<Family, QuestionTemplate[]> = TEMPLATES.reduce(
  (acc, template) => {
    (acc[template.family] ??= []).push(template);
    return acc;
  },
  {} as Record<Family, QuestionTemplate[]>,
);

/**
 * Run a template, converting an oracle failure into a rejection.
 *
 * An oracle that cannot produce a unique answer means the scenario does not support this
 * question. That is a rejection, not a pipeline failure.
 */
export function renderTemplate(
  template: QuestionTemplate,
  context: TemplateContext,
): TemplateOutput {
  let output: TemplateOutput;
  try {
    output = template.build(context);
  } catch (error) {
    if (error instanceof TemplateRejected) throw error;
    throw new TemplateRejected(`${template.name}: ${(error as Error).message}`);
  }
  if (!output.question.trim()) throw new TemplateRejected(`${template.name} produced an empty question`);
  if (output.distractors.includes(output.correctAnswer)) {
    throw new TemplateRejected(`${template.name} produced a distractor equal to the answer`);
  }
  if (new Set(output.distractors).size !== output.distractors.length) {
    throw new TemplateRejected(`${template.name} produced duplicate distractors`);
  }
  if (output.evidence.length === 0) throw new TemplateRejected(`${template.name} declared no evidence`);
  return output;
}
