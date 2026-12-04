/**
 * Validation: proving that every reference answer is derivable from the rendered page.
 *
 * This is the scientific core of OpsSight. The claim being tested is that a task's answer
 * can be recovered from the screenshot alone. That is not assumed — it is measured, and a
 * task that fails the measurement is rejected rather than shipped.
 *
 * The mechanism is two views of one scenario:
 *
 *   Scenario      the authoritative ground truth, produced by the generator
 *   ScenarioView  a reduced projection rebuilt from what was actually painted
 *
 * The same deterministic oracle runs over both. If the answers disagree, the question
 * depends on something the screenshot does not show, and the task is rejected.
 *
 * Ported from `src/opsight/validation/`.
 */

import * as oracle from "./oracle";
import type { RenderManifest } from "./factory";
import {
  METRICS,
  byId,
  impliedStatus,
  scenarioView,
  type Metric,
  type Scenario,
  type ScenarioView,
  type Status,
  type TaskPackage,
  type Alarm,
  type MaintenanceNote,
  type ProductionLine,
  type Severity,
} from "./types";

// ---------------------------------------------------------------------------
// The second view: rebuilt from the painted page
// ---------------------------------------------------------------------------

export class EvidenceError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "EvidenceError";
  }
}

/**
 * Reconstruct a ScenarioView from the rendered DOM manifest.
 *
 * Every fact is read back from the painted page: text from element text content, chart
 * values by inverting the y-axis mapping published on the SVG, schematic order from
 * bounding boxes. Nothing is copied from the scenario that produced the page — that would
 * be a copy, not a check, and would pass even when the page is drawn wrong.
 */
export function viewFromManifest(manifest: RenderManifest, scenario: Scenario): ScenarioView {
  const readText = (elementId: string): string => {
    const element = manifest.elements.get(elementId);
    if (!element) throw new EvidenceError(`element ${elementId} was not painted`);
    if (!element.visible) throw new EvidenceError(`element ${elementId} is not visible`);
    return element.text ?? "";
  };

  const readNumber = (elementId: string): number => {
    const text = readText(elementId).trim();
    const value = Number.parseFloat(text.replace(/[^0-9.\-]/g, ""));
    if (!Number.isFinite(value)) {
      throw new EvidenceError(`element ${elementId} does not contain a readable number: "${text}"`);
    }
    return value;
  };

  // Equipment readings, read from the painted tiles.
  const equipment = scenario.equipment.map((item) => {
    const hero = manifest.elements.get("hero-id")?.text?.trim() === item.id
      && !manifest.elements.has(`equip-${item.id}-temperature`);
    const readings = {} as Record<Metric, number>;
    for (const metric of METRICS) {
      readings[metric] = readNumber(hero ? `hero-${metric}` : `equip-${item.id}-${metric}`);
    }
    const statusText = readText(hero ? "hero-status" : `equip-${item.id}-status`).trim().toUpperCase();
    const status: Status =
      statusText === "CRITICAL" ? "CRITICAL" : statusText === "WARNING" ? "WARNING" : "NORMAL";
    return { ...item, readings, status, line: readText(hero ? "hero-line" : `equip-${item.id}-line`) };
  });

  // Thresholds, read from the painted threshold table.
  const thresholds = { ...scenario.thresholds };
  for (const metric of METRICS) {
    thresholds[metric] = {
      ...thresholds[metric],
      warning: readNumber(`threshold-${metric}-warning`),
      critical: readNumber(`threshold-${metric}-critical`),
    };
  }

  // Chart series, recovered by inverting the published y-axis mapping.
  const history: Record<string, Record<Metric, number[]>> = {};
  for (const item of scenario.equipment) history[item.id] = {} as Record<Metric, number[]>;
  for (const [chartId, chart] of Object.entries(manifest.charts ?? {})) {
    const metric = METRICS.find((m) => chartId.endsWith(`-${m}`));
    if (!metric) continue;
    for (const [equipmentId, points] of Object.entries(chart.series)) {
      if (!history[equipmentId]) continue;
      const values = points.map((p) => invertY(chart.axis, p));
      if (values.length > (history[equipmentId][metric]?.length ?? 0)) history[equipmentId][metric] = values;
    }
  }

  // Schematic order, derived from painted x positions rather than from the scenario.
  const nodes = scenario.equipment
    .map((item) => {
      const element = manifest.elements.get(`schematic-node-${item.id}`);
      if (!element) return null;
      return { id: item.id, x: Math.round(element.bbox[1] * 1000) * 1000 + Math.round(element.bbox[0] * 1000) };
    })
    .filter((n): n is { id: string; x: number } => n !== null)
    .sort((a, b) => a.x - b.x);

  const alarms: Alarm[] = [];
  for (let index = 0; manifest.elements.has(`alarm-${index}-equipment`); index++) {
    const severityId = `alarm-${index}-severity`;
    const severity = manifest.elements.has(severityId)
      ? readText(severityId).trim()
      : readText(`alarm-${index}`).match(/^\s*(CRITICAL|WARNING|INFO)/)?.[1];
    if (severity !== "CRITICAL" && severity !== "WARNING" && severity !== "INFO") {
      throw new EvidenceError(`alarm ${index} has no visible severity`);
    }
    alarms.push({equipmentId: readText(`alarm-${index}-equipment`), severity,
                 message: readText(`alarm-${index}-message`), metric: null});
  }
  const maintenance: MaintenanceNote[] = [];
  for (let index = 0; manifest.elements.has(`maintenance-${index}-equipment`); index++) {
    maintenance.push({equipmentId: readText(`maintenance-${index}-equipment`), note: readText(`maintenance-${index}-note`), dueInDays: 0, severity: "INFO"});
  }
  const production: ProductionLine[] = [];
  for (const elementId of manifest.elements.keys()) {
    const slug = elementId.match(/^production-(.+)-units$/)?.[1];
    if (!slug) continue;
    production.push({line: slug.split("-").map((word) => word[0].toUpperCase() + word.slice(1)).join(" "),
      unitsProduced: readNumber(elementId), efficiencyPct: readNumber(`production-${slug}-efficiency`), rateSeries: [], targetRate: 0});
  }

  // Anomalies, derived from the painted page rather than copied from the scenario.
  //
  // This matters: an anomaly *is* "the equipment whose displayed status contradicts its own
  // readings", which is a property of the painted page. Copying the scenario's anomaly list
  // would make the derivation check circular for this family — corrupting the painted status
  // would change nothing the oracle reads, and the mutation would survive for the wrong
  // reason.
  const anomalies = equipment
    .map((item) => {
      const implied = impliedStatus(item, thresholds);
      if (implied === item.status) return null;
      return {
        kind: "status_mismatch" as const,
        equipmentId: item.id,
        description: `${item.id} displays status ${item.status} while its readings imply ${implied}`,
        displayed: item.status,
        implied,
      };
    })
    .filter((a): a is NonNullable<typeof a> => a !== null);

  return {
    equipment,
    thresholds,
    alarms,
    history,
    production,
    maintenance,
    anomalies,
    schematicOrder: nodes.map((n) => n.id),
  };
}

/**
 * Invert the y-axis mapping published on the rendered SVG.
 *
 * The result is rounded to the display precision of the metric (one decimal). That is not
 * cosmetic: the oracle compares readings at display precision everywhere else, and a chart
 * painted into 92 SVG units cannot resolve a value more finely than the number printed
 * beside it. Without the rounding, a margin of exactly 0.2 in the data inverts to
 * 0.1999999 and trips the ambiguity guard — rejecting a task that a reader could answer.
 */
function invertY(
  axis: { yMin: number; yMax: number; plotTop: number; plotHeight: number },
  y: number,
): number {
  const ratio = (y - axis.plotTop) / axis.plotHeight;
  const value = axis.yMax - ratio * (axis.yMax - axis.yMin);
  return Math.round(value * 10) / 10;
}

// ---------------------------------------------------------------------------
// The five checks
// ---------------------------------------------------------------------------

export type CheckResult = {
  name: string;
  passed: boolean;
  detail: string;
};

export type ValidationResult = {
  taskId: string;
  valid: boolean;
  checks: CheckResult[];
  issues: string[];
};

/**
 * Run the five checks on one task.
 *
 * 1. Option integrity      four unique options, exactly one correct
 * 2. Answer leakage        the question never contains its own answer
 * 3. Evidence verification every declared region was painted and is visible
 * 4. Independent derivation the answer recomputed from the page must match
 * 5. Image integrity       the render manifest exists and is internally consistent
 */
export function validateTask(
  pkg: TaskPackage,
  scenario: Scenario,
  manifest: RenderManifest,
): ValidationResult {
  const checks: CheckResult[] = [];
  const issues: string[] = [];

  // 1. Option integrity
  const unique = new Set(pkg.task.options);
  const correctCount = pkg.task.options.filter((o) => o === pkg.groundTruth.correctAnswer).length;
  const optionOk = unique.size === 4 && correctCount === 1 && pkg.task.options.length === 4;
  checks.push({
    name: "Option integrity",
    passed: optionOk,
    detail: optionOk
      ? "Four unique options, exactly one correct."
      : `${pkg.task.options.length} options, ${unique.size} unique, ${correctCount} correct.`,
  });
  if (!optionOk) issues.push("option_integrity");

  // 2. Answer leakage
  const leaked = pkg.task.question
    .toLowerCase()
    .includes(pkg.groundTruth.correctAnswer.toLowerCase());
  checks.push({
    name: "Answer leakage",
    passed: !leaked,
    detail: leaked ? "The question text contains its own answer." : "The question does not contain its answer.",
  });
  if (leaked) issues.push("answer_leaked");

  // 3. Evidence verification
  const missing = pkg.evidence.filter((region) => {
    const element = manifest.elements.get(region.elementId);
    return !element || !element.visible;
  });
  const degenerate = pkg.evidence.filter((region) => {
    const [x0, y0, x1, y1] = region.bboxNormalized;
    return x1 - x0 <= 0 || y1 - y0 <= 0;
  });
  const evidenceOk = missing.length === 0 && degenerate.length === 0 && pkg.evidence.length > 0;
  checks.push({
    name: "Evidence verification",
    passed: evidenceOk,
    detail: evidenceOk
      ? `${pkg.evidence.length} regions painted, visible and non-degenerate.`
      : `${missing.length} missing, ${degenerate.length} degenerate.`,
  });
  if (!evidenceOk) issues.push("evidence_invalid");

  // 4. Independent derivation — the check that makes the whole claim measurable.
  let derivationOk = false;
  let derivationDetail = "";
  try {
    const painted = viewFromManifest(manifest, scenario);
    const recomputed = recomputeAnswer(pkg, painted);
    derivationOk = recomputed.trim().toLowerCase() === pkg.groundTruth.correctAnswer.trim().toLowerCase();
    derivationDetail = derivationOk
      ? `Re-derived "${recomputed}" from the painted page.`
      : `Painted page yields "${recomputed}", ground truth is "${pkg.groundTruth.correctAnswer}".`;
  } catch (error) {
    derivationDetail = `Could not re-derive: ${(error as Error).message}`;
  }
  checks.push({ name: "Independent derivation", passed: derivationOk, detail: derivationDetail });
  if (!derivationOk) issues.push("derivation_mismatch");

  // 5. Image integrity
  const imageOk = manifest.elements.size > 0 && manifest.scenarioId === scenario.scenarioId;
  checks.push({
    name: "Image integrity",
    passed: imageOk,
    detail: imageOk
      ? `${manifest.elements.size} painted elements recorded for ${manifest.scenarioId}.`
      : "The render manifest is missing or belongs to another scenario.",
  });
  if (!imageOk) issues.push("image_integrity");

  return {
    taskId: pkg.task.taskId,
    valid: checks.every((c) => c.passed),
    checks,
    issues,
  };
}

/**
 * Re-run the task's own template against a given view.
 *
 * This is what makes the derivation check independent: the answer is not compared to a
 * stored value, it is recomputed by the same oracle over a different source of facts.
 */
export function recomputeAnswer(pkg: TaskPackage, view: ScenarioView): string {
  const template = pkg.task.template;
  const metric = inferMetric(pkg.task.question);

  switch (template) {
    case "highest_metric":
      return oracle.highestMetricEquipment(view, metric).value;
    case "exact_reading": {
      const target = inferEquipmentId(pkg.task.question, view);
      return oracle.exactReading(view, target, metric).value;
    }
    case "alarm_equipment":
      return oracle.alarmEquipment(view, "CRITICAL").value;
    case "exceeds_critical":
      return oracle.exceedsCritical(view, metric).value;
    case "warning_band":
      return oracle.inWarningBand(view, metric).value;
    case "status_inconsistent":
      return oracle.statusInconsistent(view).value;
    case "largest_trend":
      return oracle.largestTrendChange(view, metric).value;
    case "highest_chart_current":
      return oracle.highestChartCurrent(view, metric).value;
    case "decreasing_series":
      return oracle.decreasingSeries(view, metric).value;
    case "production_leader":
      return oracle.productionLeader(view).value;
    case "alarm_temperature":
      return oracle.alarmEquipmentTemperature(view, "CRITICAL").value;
    case "vibration_with_maintenance":
      return oracle.highestVibrationWithMaintenance(view).value;
    case "alarm_line":
      return oracle.alarmLine(view, "CRITICAL").value;
    case "schematic_neighbour": {
      const target = inferEquipmentId(pkg.task.question, view);
      return oracle.schematicNeighbour(view, target, "before").value;
    }
    case "schematic_position": {
      const position = Number.parseInt(pkg.task.question.match(/position (\d+)/)?.[1] ?? "1", 10);
      return oracle.schematicPosition(view, position).value;
    }
    case "between_equipment": {
      const ids = extractIds(pkg.task.question, view);
      if (ids.length < 2) throw new Error("could not read both endpoints from the question");
      return oracle.betweenEquipment(view, ids[0], ids[1]).value;
    }
    case "anomaly_equipment":
      return oracle.anomalyEquipment(view).value;
    case "anomaly_displayed":
      return oracle.anomalyDisplayedStatus(view).value;
    case "anomaly_implied":
      return oracle.anomalyImpliedStatus(view).value;
    default:
      throw new Error(`no re-derivation registered for template ${template}`);
  }
}

function inferMetric(question: string): Metric {
  const lower = question.toLowerCase();
  for (const metric of METRICS) if (lower.includes(metric)) return metric;
  return "temperature";
}

function extractIds(text: string, view: ScenarioView): string[] {
  const ids = view.equipment.map((e) => e.id);
  return ids.filter((id) => text.includes(id));
}

function inferEquipmentId(question: string, view: ScenarioView): string {
  const found = extractIds(question, view);
  if (found.length === 0) throw new Error("could not read an equipment id from the question");
  return found[0];
}

// ---------------------------------------------------------------------------
// Mutation testing
// ---------------------------------------------------------------------------

export type MutationResult = {
  name: string;
  description: string;
  caughtBy: string;
  detected: boolean;
};

/**
 * Seven deliberate breaks applied to a task copy. The validator must catch each one.
 *
 * A surviving mutation is a blind spot in the validator, which is a real defect in the
 * benchmark rather than in the code under test.
 */
export function runMutations(
  pkg: TaskPackage,
  scenario: Scenario,
  manifest: RenderManifest,
): MutationResult[] {
  const results: MutationResult[] = [];

  const check = (
    name: string,
    description: string,
    caughtBy: string,
    mutate: () => { pkg: TaskPackage; scenario: Scenario; manifest: RenderManifest },
  ) => {
    const mutated = mutate();
    const result = validateTask(mutated.pkg, mutated.scenario, mutated.manifest);
    results.push({ name, description, caughtBy, detected: !result.valid });
  };

  // 1. Reference answer replaced with a distractor.
  check("answer_swapped", "Reference answer replaced with a distractor", "DOM re-derivation", () => {
    const wrong = pkg.task.options.find((o) => o !== pkg.groundTruth.correctAnswer)!;
    return {
      pkg: { ...pkg, groundTruth: { ...pkg.groundTruth, correctAnswer: wrong } },
      scenario,
      manifest,
    };
  });

  // 2. One option duplicated.
  check("option_duplicated", "One option duplicated", "Option integrity", () => ({
    pkg: {
      ...pkg,
      task: { ...pkg.task, options: [pkg.task.options[0], pkg.task.options[0], pkg.task.options[1], pkg.task.options[2]] },
    },
    scenario,
    manifest,
  }));

  // 3. Answer appended to the question.
  check("answer_leaked", "Answer appended to the question", "Leakage check", () => ({
    pkg: {
      ...pkg,
      task: { ...pkg.task, question: `${pkg.task.question} (${pkg.groundTruth.correctAnswer})` },
    },
    scenario,
    manifest,
  }));

  // 4. All evidence regions removed.
  check("evidence_dropped", "All evidence regions removed", "Evidence check", () => ({
    pkg: { ...pkg, evidence: [] },
    scenario,
    manifest,
  }));

  // 5. Every bounding box collapsed to zero area.
  check("evidence_degenerate", "Every bounding box collapsed to zero area", "Bounding-box check", () => ({
    pkg: {
      ...pkg,
      evidence: pkg.evidence.map((r) => ({ ...r, bboxNormalized: [0.5, 0.5, 0.5, 0.5] as [number, number, number, number] })),
    },
    scenario,
    manifest,
  }));

  // 6. The render manifest emptied, so the image cannot be verified.
  check("image_hash_corrupted", "Render manifest emptied", "Image integrity", () => ({
    pkg,
    scenario,
    manifest: { ...manifest, elements: new Map() },
  }));

  // 7. Painted evidence changed, so the page no longer supports the answer.
  //
  // The corruption must target an element the *question* actually reads, and must change the
  // value in the direction that flips the answer. Corrupting a reading tile for a schematic
  // question changes nothing the oracle looks at, so the validator correctly passes and the
  // mutation "survives" for the wrong reason. Corrupting the answer's own tile to a *higher*
  // value can also preserve the answer, which is the same false negative wearing a different
  // mask.
  check("rendered_value_corrupted", "Painted evidence changed", "DOM re-derivation", () => {
    const elements = new Map(manifest.elements);
    const charts = manifest.charts ? { ...manifest.charts } : undefined;
    const corruption = corruptionTarget(pkg, manifest);
    if (corruption) {
      const element = elements.get(corruption.elementId);
      if (element) {
        elements.set(corruption.elementId, {
          ...element,
          text: corruption.text ?? element.text,
          bbox: corruption.bbox ?? element.bbox,
        });
      }
      // Chart mutations change the painted geometry, because that is what the validator
      // inverts. Flatten the answer's series to the bottom of the plot.
      if (corruption.chart && charts) {
        const chart = charts[corruption.chart.chartId];
        if (chart) {
          const flat = chart.series[corruption.chart.equipmentId];
          if (flat) {
            charts[corruption.chart.chartId] = {
              ...chart,
              series: {
                ...chart.series,
                [corruption.chart.equipmentId]: flat.map(
                  () => chart.axis.plotTop + chart.axis.plotHeight,
                ),
              },
            };
          }
        }
      }
    }
    return { pkg, scenario, manifest: { ...manifest, elements, charts } };
  });

  return results;
}

type Corruption = {
  elementId: string;
  text?: string;
  bbox?: [number, number, number, number];
  /** For chart mutations: replace the painted series with a flat line. */
  chart?: { chartId: string; equipmentId: string };
};

/**
 * The painted element whose value the answer depends on, and the value that breaks it.
 *
 * A mutation that corrupts unrelated evidence is a semantic no-op: it changes nothing the
 * oracle reads, so the validator passes and the mutation appears to survive. Targeting the
 * element the question actually uses — and moving it in the direction that flips the answer
 * — is what makes the mutation meaningful.
 */
function corruptionTarget(pkg: TaskPackage, manifest: RenderManifest): Corruption | null {
  const answer = pkg.groundTruth.correctAnswer;
  const question = pkg.task.question.toLowerCase();
  const metric = (["temperature", "pressure", "vibration", "current", "power"] as const).find(
    (m) => question.includes(m),
  );

  // The equipment the answer names. The answer itself is the most reliable source: for
  // schematic and chart templates the evidence is a node or a chart, not an `equip-` tile,
  // so scanning evidence alone would miss it and the mutation would silently no-op.
  const answerEquipment = /^[A-Z]+-\d+$/.test(answer) ? answer : firstEquipmentId(pkg);

  switch (pkg.task.template) {
    case "highest_metric":
    case "exceeds_critical":
    case "warning_band":
    case "vibration_with_maintenance": {
      // Drive the answer's own reading to the floor, so it can no longer win the comparison.
      const id = answerEquipment ?? firstEquipmentId(pkg);
      return id && metric ? { elementId: `equip-${id}-${metric}`, text: "0.1" } : null;
    }
    case "exact_reading": {
      // The answer is the number itself; paint a different one.
      const id = firstEquipmentId(pkg);
      return id && metric ? { elementId: `equip-${id}-${metric}`, text: "999.9" } : null;
    }
    case "status_inconsistent":
    case "anomaly_equipment":
    case "anomaly_displayed":
    case "anomaly_implied": {
      // Make the displayed label agree with the readings, so no inconsistency remains.
      // The replacement must differ from what is painted: if the label already reads
      // NORMAL, writing NORMAL again is a no-op and the mutation survives for the wrong
      // reason.
      const id = answerEquipment ?? firstEquipmentId(pkg);
      if (!id) return null;
      const painted = manifest.elements.get(`equip-${id}-status`)?.text?.trim().toUpperCase();
      const replacement = painted === "NORMAL" ? "CRITICAL" : "NORMAL";
      return { elementId: `equip-${id}-status`, text: replacement };
    }
    case "alarm_equipment":
    case "alarm_line":
      return { elementId: "alarm-0-equipment", text: "X-000" };
    case "alarm_temperature": {
      // The answer is the alarmed machine's temperature; paint a different one.
      const id = firstEquipmentId(pkg);
      return id ? { elementId: `equip-${id}-temperature`, text: "999.9" } : null;
    }
    case "schematic_neighbour":
    case "schematic_position":
    case "between_equipment": {
      // Move the answer node to the far right so the painted order no longer matches.
      const id = answerEquipment ?? firstEquipmentId(pkg);
      return id ? { elementId: `schematic-node-${id}`, bbox: [0.92, 0.8, 0.99, 0.9] } : null;
    }
    case "highest_chart_current":
    case "largest_trend":
    case "decreasing_series": {
      // Flatten the answer's series so it is no longer the highest, the largest rise, or
      // the only fall. Chart values are recovered by inverting the published axis mapping,
      // so the mutation has to change the painted geometry, not a text node.
      const id = answerEquipment ?? firstEquipmentId(pkg);
      return id && metric
        ? { elementId: `chart-multi-${metric}`, chart: { chartId: `chart-multi-${metric}`, equipmentId: id } }
        : null;
    }
    case "production_leader":
      return { elementId: "panel-production", text: "Line Z 0 0.0%" };
    default:
      return null;
  }
}

function firstEquipmentId(pkg: TaskPackage): string | null {
  for (const region of pkg.evidence) {
    const match = region.elementId.match(/^equip-([A-Z]+-\d+)-/);
    if (match) return match[1];
  }
  return null;
}

/** A quick sanity check used by the UI: does the painted page still imply the answer? */
export function derivationHolds(
  pkg: TaskPackage,
  scenario: Scenario,
  manifest: RenderManifest,
): boolean {
  try {
    const painted = viewFromManifest(manifest, scenario);
    return recomputeAnswer(pkg, painted) === pkg.groundTruth.correctAnswer;
  } catch {
    return false;
  }
}

/** Exposed so the UI can show what the painted page actually implies. */
export function paintedAnswer(
  pkg: TaskPackage,
  scenario: Scenario,
  manifest: RenderManifest,
): { value: string | null; error: string | null } {
  try {
    const painted = viewFromManifest(manifest, scenario);
    return { value: recomputeAnswer(pkg, painted), error: null };
  } catch (error) {
    return { value: null, error: (error as Error).message };
  }
}

export { impliedStatus, byId };
