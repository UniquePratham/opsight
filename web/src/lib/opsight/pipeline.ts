/**
 * The pipeline: one call that runs every stage and returns everything it produced.
 *
 * The stages are deliberately separate and each writes a typed artefact the next reads:
 *
 *   plan      spread N scenarios across the variation axes
 *   generate  a validated structured scenario per request
 *   render    paint the dashboard and record what was painted
 *   question  derive tasks from the scenario, rejecting ill-posed ones
 *   validate  re-derive every answer from the painted page
 *
 * The oracle never calls a model, so a reference answer is a computation rather than a
 * judgement. That is what makes the validation check meaningful.
 */

import { buildTasks, type RenderManifest } from "./factory";
import { generateScenario, planRequests, type GenerationRequest } from "./generator";
import { SeedStream } from "./prng";
import { runMutations, validateTask, type MutationResult, type ValidationResult } from "./validation";
import {
  type Family,
  type Scenario,
  type TaskPackage,
} from "./types";

export type PipelineOptions = {
  count: number;
  seed: number;
  tasksPerScenario: number;
  anomalyRate: number;
  historyPoints: number;
  families?: readonly Family[];
};

export type ScenarioRun = {
  scenario: Scenario;
  manifest: RenderManifest;
  packages: TaskPackage[];
  validations: ValidationResult[];
  rejected: Array<{ template: string; reason: string }>;
};

export type MutationSample = {
  taskId: string;
  template: string;
  family: string;
  mutation: string;
  detected: boolean;
};

export type PipelineResult = {
  options: PipelineOptions;
  runs: ScenarioRun[];
  tasks: TaskPackage[];
  validations: ValidationResult[];
  mutations: MutationResult[];
  /** Per-sample detail, so a survivor can be traced to the template that missed it. */
  mutationSamples: MutationSample[];
  stats: {
    scenarios: number;
    tasks: number;
    valid: number;
    invalid: number;
    rejectedTemplates: Record<string, number>;
    families: Record<string, number>;
    difficulties: Record<string, number>;
    layouts: Record<string, number>;
    themes: Record<string, number>;
    durationMs: number;
  };
};

/**
 * Run the whole pipeline.
 *
 * `render` is injected rather than imported so the same pipeline can run against a real
 * DOM (in the browser) or a synthetic manifest (in a test). That keeps the pipeline pure
 * and makes it testable without a browser.
 */
export function runPipeline(
  options: PipelineOptions,
  render: (scenario: Scenario) => RenderManifest,
): PipelineResult {
  const started = performance.now();
  const requests: GenerationRequest[] = planRequests(options.count, options.seed, {
    anomalyRate: options.anomalyRate,
    historyPoints: options.historyPoints,
  });

  const runs: ScenarioRun[] = [];
  const rejectedTemplates: Record<string, number> = {};

  for (const request of requests) {
    const scenario = generateScenario(request);
    const manifest = render(scenario);
    const stream = new SeedStream(scenario.seed, `tasks:${scenario.scenarioId}`);
    const { packages, rejected } = buildTasks(scenario, manifest, {
      tasksPerScenario: options.tasksPerScenario,
      families: options.families,
      stream,
    });

    for (const item of rejected) {
      rejectedTemplates[item.template] = (rejectedTemplates[item.template] ?? 0) + 1;
    }

    const validations = packages.map((pkg) => validateTask(pkg, scenario, manifest));
    runs.push({ scenario, manifest, packages, validations, rejected });
  }

  const tasks = runs.flatMap((run) => run.packages);
  const validations = runs.flatMap((run) => run.validations);

  // Mutation testing runs on a sample: one task per family, so every template-aware
  // mutation is exercised without re-validating the whole dataset seven times. The results
  // are then aggregated by mutation name: a mutation is only "detected" if every sample
  // caught it, because one survivor anywhere is a blind spot.
  const sample = pickMutationSample(runs);
  const rawMutations = sample.flatMap(({ pkg, scenario, manifest }) =>
    runMutations(pkg, scenario, manifest).map((mutation) => ({
      ...mutation,
      taskId: pkg.task.taskId,
      template: pkg.task.template,
      family: pkg.task.family,
    })),
  );
  const mutations = aggregateMutations(rawMutations);
  const mutationSamples: MutationSample[] = rawMutations.map((m) => ({
    taskId: m.taskId,
    template: m.template,
    family: m.family,
    mutation: m.name,
    detected: m.detected,
  }));

  const families: Record<string, number> = {};
  const difficulties: Record<string, number> = {};
  const layouts: Record<string, number> = {};
  const themes: Record<string, number> = {};
  for (const pkg of tasks) {
    families[pkg.task.family] = (families[pkg.task.family] ?? 0) + 1;
    difficulties[pkg.task.difficulty] = (difficulties[pkg.task.difficulty] ?? 0) + 1;
    layouts[pkg.task.layout] = (layouts[pkg.task.layout] ?? 0) + 1;
    themes[pkg.task.theme] = (themes[pkg.task.theme] ?? 0) + 1;
  }

  return {
    options,
    runs,
    tasks,
    validations,
    mutations,
    mutationSamples,
    stats: {
      scenarios: runs.length,
      tasks: tasks.length,
      valid: validations.filter((v) => v.valid).length,
      invalid: validations.filter((v) => !v.valid).length,
      rejectedTemplates,
      families,
      difficulties,
      layouts,
      themes,
      durationMs: performance.now() - started,
    },
  };
}

/** One task per family, so every mutation is exercised against a real template. */
function pickMutationSample(runs: ScenarioRun[]) {
  const seen = new Set<Family>();
  const sample: Array<{ pkg: TaskPackage; scenario: Scenario; manifest: RenderManifest }> = [];
  for (const run of runs) {
    for (const pkg of run.packages) {
      if (seen.has(pkg.task.family)) continue;
      seen.add(pkg.task.family);
      sample.push({ pkg, scenario: run.scenario, manifest: run.manifest });
    }
  }
  return sample;
}

/**
 * Collapse per-sample mutation results into one row per mutation.
 *
 * A mutation counts as detected only if every sample caught it. One survivor anywhere is a
 * blind spot, and reporting "6 of 7 detected" while hiding which sample missed it would
 * overstate the validator's coverage.
 */
function aggregateMutations(
  results: Array<MutationResult & { taskId: string; template: string; family: string }>,
): MutationResult[] {
  const byName = new Map<string, { meta: MutationResult; total: number; caught: number }>();
  for (const result of results) {
    const entry = byName.get(result.name);
    if (entry) {
      entry.total += 1;
      if (result.detected) entry.caught += 1;
    } else {
      byName.set(result.name, { meta: result, total: 1, caught: result.detected ? 1 : 0 });
    }
  }
  return [...byName.values()].map(({ meta, total, caught }) => ({
    ...meta,
    detected: caught === total,
    description: `${meta.description} (${caught}/${total} samples)`,
  }));
}

export { planRequests, generateScenario };
