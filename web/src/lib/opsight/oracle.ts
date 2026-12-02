/**
 * Reference-answer calculation.
 *
 * Every answer is computed by deterministic code over a `ScenarioView`. The same functions
 * run twice during validation:
 *
 *   1. over the view built from the scenario (the authoritative ground truth), and
 *   2. over the view reconstructed from the rendered DOM (what is actually visible).
 *
 * If the two disagree, the question depends on something the screenshot does not show, and
 * the task is rejected. That is the mechanism that makes "the answer is visible in the
 * image" a measured property rather than an assumption.
 *
 * Ported from `src/opsight/questions/oracle.py`. Every calculator throws when the scenario
 * cannot support a unique answer; the caller treats that as a rejection, not a failure.
 */

import {
  METRICS,
  METRIC_LABELS,
  METRIC_UNITS,
  byId,
  impliedStatus,
  type Metric,
  type ScenarioView,
  type Status,
} from "./types";

export type Answer = { value: string; trace: string[] };

function fmt(value: number, decimals = 1): string {
  return value.toFixed(decimals);
}

// ---------------------------------------------------------------------------
// Family A: OCR and identification
// ---------------------------------------------------------------------------

export function highestMetricEquipment(view: ScenarioView, metric: Metric): Answer {
  const ranked = [...view.equipment].sort(
    (a, b) => b.readings[metric] - a.readings[metric],
  );
  const top = ranked[0];
  if (ranked.length > 1) {
    const margin = top.readings[metric] - ranked[1].readings[metric];
    if (margin < 0.2) {
      throw new Error(
        `top two ${metric} readings are within ${margin.toFixed(2)}, so the maximum is ambiguous`,
      );
    }
  }
  return {
    value: top.id,
    trace: [
      `Read ${METRIC_LABELS[metric]} for all ${view.equipment.length} equipment items.`,
      `Maximum is ${fmt(top.readings[metric])} ${METRIC_UNITS[metric]} on ${top.id}.`,
    ],
  };
}

export function exactReading(view: ScenarioView, equipmentId: string, metric: Metric): Answer {
  const item = byId(view, equipmentId);
  const value = item.readings[metric];
  return {
    value: fmt(value),
    trace: [`${equipmentId} ${METRIC_LABELS[metric]} reads ${fmt(value)} ${METRIC_UNITS[metric]}.`],
  };
}

export function alarmEquipment(view: ScenarioView, severity: string): Answer {
  const matches = view.alarms.filter((a) => a.severity === severity);
  if (matches.length === 0) throw new Error(`no ${severity} alarm in scenario`);
  const target = matches[0];
  return {
    value: target.equipmentId,
    trace: [`First ${severity} alarm names ${target.equipmentId}: '${target.message}'.`],
  };
}

// ---------------------------------------------------------------------------
// Family B: threshold and status reasoning
// ---------------------------------------------------------------------------

export function exceedsCritical(view: ScenarioView, metric: Metric): Answer {
  const threshold = view.thresholds[metric];
  const over = view.equipment.filter((e) => e.readings[metric] >= threshold.critical);
  if (over.length !== 1) {
    throw new Error(
      `expected exactly one equipment above the ${metric} critical threshold, found ${over.length}`,
    );
  }
  const item = over[0];
  return {
    value: item.id,
    trace: [
      `Critical ${METRIC_LABELS[metric]} threshold is ${fmt(threshold.critical)} ${threshold.unit}.`,
      `${item.id} reads ${fmt(item.readings[metric])}, which is at or above the threshold.`,
    ],
  };
}

export function inWarningBand(view: ScenarioView, metric: Metric): Answer {
  const threshold = view.thresholds[metric];
  const band = view.equipment.filter(
    (e) => e.readings[metric] >= threshold.warning && e.readings[metric] < threshold.critical,
  );
  if (band.length !== 1) {
    throw new Error(
      `expected exactly one equipment in the ${metric} warning band, found ${band.length}`,
    );
  }
  const item = band[0];
  return {
    value: item.id,
    trace: [
      `Warning band is ${fmt(threshold.warning)} to below ${fmt(threshold.critical)} ${threshold.unit}.`,
      `${item.id} reads ${fmt(item.readings[metric])}, inside that band.`,
    ],
  };
}

/** The equipment whose displayed status disagrees with its own readings. */
export function statusInconsistent(view: ScenarioView): Answer {
  const inconsistent = view.equipment.filter(
    (e) => impliedStatus(e, view.thresholds) !== e.status,
  );
  if (inconsistent.length !== 1) {
    throw new Error(`expected exactly one inconsistent status, found ${inconsistent.length}`);
  }
  const item = inconsistent[0];
  const implied = impliedStatus(item, view.thresholds);
  return {
    value: item.id,
    trace: [
      `${item.id} displays ${item.status}.`,
      `Its readings imply ${implied} against the displayed thresholds.`,
    ],
  };
}

// ---------------------------------------------------------------------------
// Family C: chart and trend
// ---------------------------------------------------------------------------

/** The equipment whose charted series rises the most from first to last point. */
export function largestTrendChange(view: ScenarioView, metric: Metric): Answer {
  const deltas: Array<[string, number]> = [];
  for (const [equipmentId, series] of Object.entries(view.history)) {
    const values = series[metric];
    if (!values || values.length < 2) continue;
    deltas.push([equipmentId, values[values.length - 1] - values[0]]);
  }
  if (deltas.length === 0) throw new Error(`no charted ${metric} series with more than one point`);
  deltas.sort((a, b) => b[1] - a[1]);
  const [bestId, bestDelta] = deltas[0];
  if (bestDelta <= 0) throw new Error(`no equipment shows a rising ${metric} trend`);
  if (deltas.length > 1 && bestDelta - deltas[1][1] < 0.4) {
    throw new Error(
      `top two ${metric} increases differ by only ${(bestDelta - deltas[1][1]).toFixed(2)}, so the largest increase is ambiguous`,
    );
  }
  return {
    value: bestId,
    trace: [
      `Compare first and last plotted point of each ${METRIC_LABELS[metric]} series.`,
      `${bestId} rises by ${fmt(bestDelta)} ${METRIC_UNITS[metric]}, the largest increase.`,
    ],
  };
}

/** The series whose final plotted value is highest. */
export function highestChartCurrent(view: ScenarioView, metric: Metric): Answer {
  const finals: Array<[string, number]> = [];
  for (const [equipmentId, series] of Object.entries(view.history)) {
    const values = series[metric];
    if (!values || values.length === 0) continue;
    finals.push([equipmentId, values[values.length - 1]]);
  }
  if (finals.length === 0) throw new Error(`no charted ${metric} series`);
  finals.sort((a, b) => b[1] - a[1]);
  const [bestId, bestValue] = finals[0];
  if (finals.length > 1 && bestValue - finals[1][1] < 0.2) {
    throw new Error(
      `top two final ${metric} values differ by only ${(bestValue - finals[1][1]).toFixed(2)}, so the highest is ambiguous`,
    );
  }
  return {
    value: bestId,
    trace: [
      `Read the rightmost point of each ${METRIC_LABELS[metric]} series.`,
      `${bestId} ends at ${fmt(bestValue)} ${METRIC_UNITS[metric]}, the highest.`,
    ],
  };
}

export function decreasingSeries(view: ScenarioView, metric: Metric): Answer {
  const deltas: Array<[string, number]> = [];
  for (const [equipmentId, series] of Object.entries(view.history)) {
    const values = series[metric];
    if (!values || values.length < 2) continue;
    deltas.push([equipmentId, values[values.length - 1] - values[0]]);
  }
  const falling = deltas.filter(([, delta]) => delta < 0);
  if (falling.length !== 1) {
    throw new Error(`expected exactly one falling ${metric} series, found ${falling.length}`);
  }
  const [bestId, delta] = falling[0];
  return {
    value: bestId,
    trace: [`${bestId} falls by ${fmt(Math.abs(delta))} ${METRIC_UNITS[metric]} across the chart.`],
  };
}

export function productionLeader(view: ScenarioView): Answer {
  const best = view.production.reduce((a, b) => (b.unitsProduced > a.unitsProduced ? b : a));
  return {
    value: best.line,
    trace: [
      `${best.line} produced ${best.unitsProduced.toLocaleString("en-US")} units, the highest of ${view.production.length} lines.`,
    ],
  };
}

// ---------------------------------------------------------------------------
// Family D: cross-panel relationship
// ---------------------------------------------------------------------------

/** Join the alarm panel to the equipment panel: who is alarmed, and what do they read? */
export function alarmEquipmentTemperature(view: ScenarioView, severity: string): Answer {
  const matches = view.alarms.filter((a) => a.severity === severity);
  if (matches.length === 0) throw new Error(`no ${severity} alarm in scenario`);
  const target = matches[0];
  const item = byId(view, target.equipmentId);
  return {
    value: fmt(item.readings.temperature),
    trace: [
      `Alarm panel lists ${target.equipmentId} at ${severity} severity.`,
      `Equipment panel shows ${target.equipmentId} temperature ${fmt(item.readings.temperature)} ${METRIC_UNITS.temperature}.`,
    ],
  };
}

/**
 * Intersect the equipment panel with the maintenance queue.
 *
 * At least two machines must be in the queue, otherwise the answer is simply "the only
 * maintained machine" and the vibration comparison — the actual reasoning — is not
 * required. That case is rejected rather than shipped as a trivially answerable task.
 */
export function highestVibrationWithMaintenance(view: ScenarioView): Answer {
  const maintained = new Set(view.maintenance.map((note) => note.equipmentId));
  const candidates = view.equipment.filter((e) => maintained.has(e.id));
  if (candidates.length < 2) {
    throw new Error(
      `only ${candidates.length} maintained equipment item(s); the vibration comparison is trivial`,
    );
  }
  const ranked = [...candidates].sort((a, b) => b.readings.vibration - a.readings.vibration);
  const best = ranked[0];
  if (best.readings.vibration - ranked[1].readings.vibration < 0.2) {
    throw new Error("the top two maintained vibration readings are too close to be unambiguous");
  }
  return {
    value: best.id,
    trace: [
      `Maintenance queue names ${[...maintained].sort().join(", ")}.`,
      `Of those, ${best.id} has the highest vibration at ${fmt(best.readings.vibration)} ${METRIC_UNITS.vibration}.`,
    ],
  };
}

/** Join the alarm panel to the equipment panel to find the production line. */
export function alarmLine(view: ScenarioView, severity: string): Answer {
  const matches = view.alarms.filter((a) => a.severity === severity);
  if (matches.length === 0) throw new Error(`no ${severity} alarm in scenario`);
  const target = matches[0];
  const item = byId(view, target.equipmentId);
  return {
    value: item.line,
    trace: [`${severity} alarm names ${target.equipmentId}.`, `${target.equipmentId} is assigned to ${item.line}.`],
  };
}

// ---------------------------------------------------------------------------
// Family E: spatial and layout
// ---------------------------------------------------------------------------

export function schematicNeighbour(
  view: ScenarioView,
  equipmentId: string,
  direction: "before" | "after",
): Answer {
  const order = view.schematicOrder;
  const index = order.indexOf(equipmentId);
  if (index < 0) throw new Error(`${equipmentId} is not in the schematic`);
  const targetIndex = direction === "before" ? index - 1 : index + 1;
  if (targetIndex < 0 || targetIndex >= order.length) {
    throw new Error(`${equipmentId} has no neighbour ${direction} it in the schematic`);
  }
  return {
    value: order[targetIndex],
    trace: [
      `Schematic order is ${order.join(" -> ")}.`,
      `${equipmentId} is at position ${index + 1}; the node ${direction} it is ${order[targetIndex]}.`,
    ],
  };
}

export function schematicPosition(view: ScenarioView, position: number): Answer {
  const order = view.schematicOrder;
  if (position < 1 || position > order.length) {
    throw new Error(`schematic has no position ${position}`);
  }
  return {
    value: order[position - 1],
    trace: [`Schematic order is ${order.join(" -> ")}; position ${position} is ${order[position - 1]}.`],
  };
}

export function betweenEquipment(view: ScenarioView, leftId: string, rightId: string): Answer {
  const order = view.schematicOrder;
  const left = order.indexOf(leftId);
  const right = order.indexOf(rightId);
  if (left < 0 || right < 0) throw new Error("both endpoints must be in the schematic");
  if (Math.abs(left - right) !== 2) {
    throw new Error(`${leftId} and ${rightId} are not separated by exactly one node`);
  }
  const middle = order[Math.min(left, right) + 1];
  return {
    value: middle,
    trace: [
      `Schematic order is ${order.join(" -> ")}.`,
      `${leftId} and ${rightId} are separated by exactly one node: ${middle}.`,
    ],
  };
}

// ---------------------------------------------------------------------------
// Family F: anomaly detection
// ---------------------------------------------------------------------------

export function anomalyEquipment(view: ScenarioView): Answer {
  if (view.anomalies.length === 0) throw new Error("scenario has no injected anomaly");
  const anomaly = view.anomalies[0];
  return {
    value: anomaly.equipmentId,
    trace: [`Recorded anomaly: ${anomaly.description}.`, `The equipment is ${anomaly.equipmentId}.`],
  };
}

export function anomalyDisplayedStatus(view: ScenarioView): Answer {
  if (view.anomalies.length === 0) throw new Error("scenario has no injected anomaly");
  const anomaly = view.anomalies[0];
  return {
    value: anomaly.displayed,
    trace: [
      `${anomaly.equipmentId} displays ${anomaly.displayed} while its readings imply ${anomaly.implied}.`,
    ],
  };
}

export function anomalyImpliedStatus(view: ScenarioView): Answer {
  if (view.anomalies.length === 0) throw new Error("scenario has no injected anomaly");
  const anomaly = view.anomalies[0];
  return {
    value: anomaly.implied,
    trace: [
      `${anomaly.equipmentId} readings imply ${anomaly.implied} against the displayed thresholds.`,
    ],
  };
}

export function countByStatus(view: ScenarioView, status: Status): Answer {
  const count = view.equipment.filter((e) => e.status === status).length;
  return {
    value: String(count),
    trace: [`${count} of ${view.equipment.length} equipment items display ${status}.`],
  };
}

/** Every metric, for callers that need to iterate the same order the oracle does. */
export const ORACLE_METRICS = METRICS;
