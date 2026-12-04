/**
 * Prepare the site's data from the real OpsSight dataset.
 *
 * Nothing here is hand-written: every number the site shows comes from
 * datasets/demo and reports/latest. If the dataset changes, re-running this
 * script changes the site.
 */
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, copyFileSync, statSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { validatePublicData } from "./validate-public.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const webRoot = join(here, "..");
const repoRoot = join(webRoot, "..");
const datasetDir = process.env.OPSIGHT_DATASET ?? join(repoRoot, "datasets", "full");
const reportDir = process.env.OPSIGHT_REPORT ?? join(repoRoot, "reports", "release");
const researchDir = process.env.OPSIGHT_RESEARCH ?? join(reportDir, "research");
const outDir = join(webRoot, "src", "data");
const publicDir = join(webRoot, "public");

const readJson = (path) => JSON.parse(readFileSync(path, "utf8"));
const ensure = (dir) => mkdirSync(dir, { recursive: true });

/**
 * On Vercel the project root is `web/`, so the parent dataset is not uploaded.
 * The prepared artefacts are committed instead, and this script becomes a no-op
 * when the source dataset is absent but the prepared data is present.
 */
function preparedDataExists() {
  return (
    existsSync(join(outDir, "dataset.json")) &&
    existsSync(join(publicDir, "tasks")) &&
    readdirSync(join(publicDir, "tasks")).length > 0
  );
}

if (!existsSync(datasetDir) || !existsSync(reportDir)) {
  if (preparedDataExists()) {
    validatePublicData(readJson(join(outDir, "dataset.json")));
    console.log(
      "prepare-data: source dataset not present; using the committed prepared data. " +
        "Run `opssight generate` and `opssight report` to refresh it.",
    );
    process.exit(0);
  }
  console.error(
    `prepare-data: dataset not found at ${datasetDir} and no prepared data is committed.\n` +
      "Run: opssight generate --count 40 --seed 42 --output datasets/demo\n" +
      "     opssight report --run runs/latest --dataset datasets/demo --output reports/latest",
  );
  process.exit(1);
}

function countBy(items, key) {
  const out = {};
  for (const item of items) {
    const value = key(item);
    out[value] = (out[value] ?? 0) + 1;
  }
  return Object.fromEntries(Object.entries(out).sort((a, b) => b[1] - a[1]));
}

// ---------------------------------------------------------------------------
// Tasks
// ---------------------------------------------------------------------------
const tasksDir = join(datasetDir, "tasks");
const taskIds = readdirSync(tasksDir).filter((name) => statSync(join(tasksDir, name)).isDirectory());

const tasks = taskIds.map((taskId) => {
  const dir = join(tasksDir, taskId);
  const task = readJson(join(dir, "task.json"));
  const truth = readJson(join(dir, "ground_truth.json"));
  const evidence = readJson(join(dir, "evidence.json"));
  const manifest = readJson(join(dir, "manifest.json"));
  return {
    taskId: task.task_id,
    scenarioId: task.scenario_id,
    family: task.family,
    template: task.template,
    question: task.question,
    options: task.options,
    difficulty: task.difficulty,
    layout: task.layout,
    theme: task.theme,
    complexity: task.complexity,
    resolution: `${task.resolution.width}x${task.resolution.height}`,
    crossPanel: task.requires_cross_panel,
    answer: truth.correct_answer,
    trace: truth.calculation_trace,
    evidence: evidence.evidence_regions.map((region) => ({
      elementId: region.element_id,
      description: region.description,
      bbox: region.bbox_normalized,
    })),
    imageSha256: manifest.image_sha256,
    seed: manifest.seed,
  };
});

tasks.sort((a, b) => a.taskId.localeCompare(b.taskId));

// ---------------------------------------------------------------------------
// Scenarios
// ---------------------------------------------------------------------------
const scenariosDir = join(datasetDir, "scenarios");
const scenarioIds = readdirSync(scenariosDir)
  .filter((name) => statSync(join(scenariosDir, name)).isDirectory())
  // A scenario directory can exist with only a rendered image when every task it
  // produced was already over quota, so `scenario.json` was never written. Those
  // directories are skipped rather than crashing the build.
  .filter((name) => existsSync(join(scenariosDir, name, "scenario.json")));

const scenarios = scenarioIds.map((scenarioId) => {
  const scenario = readJson(join(scenariosDir, scenarioId, "scenario.json"));
  return {
    scenarioId: scenario.scenario_id,
    facility: scenario.facility,
    area: scenario.area,
    layout: scenario.layout,
    theme: scenario.theme,
    complexity: scenario.complexity,
    resolution: `${scenario.resolution.width}x${scenario.resolution.height}`,
    equipmentCount: scenario.equipment.length,
    alarmCount: scenario.alarms.length,
    anomalyCount: scenario.anomalies.length,
    timestamp: scenario.timestamp,
  };
});

scenarios.sort((a, b) => a.scenarioId.localeCompare(b.scenarioId));

// ---------------------------------------------------------------------------
// Report
// ---------------------------------------------------------------------------
const report = readJson(join(reportDir, "report.json"));
const generationPath = join(datasetDir, "generation_report.json");
const generation = existsSync(generationPath) ? readJson(generationPath) : null;

const models = report.models.map((model) => ({
  name: model.metadata.name,
  provider: model.metadata.provider,
  modelId: model.metadata.model_id,
  questionConditioned: model.metadata.supports_question_conditioning,
  notes: model.metadata.notes,
  skipped: model.skipped,
  skipReason: model.skip_reason,
  metrics: model.metrics,
}));

const validation = report.validation?.validation ?? null;
const mutations = report.validation?.mutations ?? null;
const counterfactuals = report.validation?.counterfactuals ?? [];

// ---------------------------------------------------------------------------
// Research bundle
//
// The pipeline writes this; the site never computes a statistic itself, so it
// cannot disagree with the pipeline. Absent on a fresh checkout, in which case
// the site falls back to the report alone.
// ---------------------------------------------------------------------------
const researchPath = join(researchDir, "research.json");
const research = existsSync(researchPath) ? readJson(researchPath) : null;
if (!research) throw new Error("Release research bundle is required; run scripts/build_release.py");
for (const model of models) {
  const canonical = research.models.find((entry) => entry.model === model.name);
  if (!canonical || JSON.stringify(canonical.metrics) !== JSON.stringify(model.metrics)) {
    throw new Error(`Contradictory metrics for ${model.name}`);
  }
  // Metrics are computed over the accepted population: generated tasks minus the ones the
  // validation audit rejected. Asserting equality with the generated count would force a
  // rejected task back into the denominator.
  const accepted = tasks.length - research.validation.invalid;
  if (!model.skipped && model.metrics.total_tasks !== accepted) {
    throw new Error(
      `Stale run for ${model.name}: ${model.metrics.total_tasks} scored versus ${accepted} accepted tasks`,
    );
  }
  if (!model.skipped && model.metrics.excluded !== research.validation.invalid) {
    throw new Error(`Exclusion count for ${model.name} does not match the audit`);
  }
}
const researchTasksPath = join(researchDir, "tasks.json");
const researchTasks = existsSync(researchTasksPath) ? readJson(researchTasksPath) : null;
if (!researchTasks || researchTasks.length !== tasks.length) throw new Error("Complete task split metadata is required");

// Merge the research metadata onto each task, so the browser can filter by
// split, validation status and measured difficulty.
if (researchTasks) {
  const byId = new Map(researchTasks.map((t) => [t.task_id, t]));
  for (const task of tasks) {
    const extra = byId.get(task.taskId);
    if (!extra) continue;
    task.split = extra.split;
    task.valid = extra.valid;
    task.difficultyScore = extra.difficulty_score;
  }
}

const protectedIds = new Set(tasks.filter((task) => task.split === "test").map((task) => task.taskId));
const protectedScenarios = new Set(tasks.filter((task) => task.split === "test").map((task) => task.scenarioId));
for (const task of tasks) {
  task.access = protectedIds.has(task.taskId) ? "protected_test" : "public_demo";
  if (protectedIds.has(task.taskId)) {
    for (const key of ["answer", "trace", "evidence", "seed", "difficultyScore"]) delete task[key];
  }
}
for (const scenario of scenarios) {
  scenario.protected = protectedScenarios.has(scenario.scenarioId);
  if (scenario.protected) {
    for (const key of ["equipmentCount", "alarmCount", "anomalyCount", "timestamp"]) delete scenario[key];
  }
}
// Confusion matrices and difficulty margins can encode private references even
// when task records are safe. Public reports use aggregate rates only.
for (const model of models) delete model.metrics.confusion;
for (const model of research.models) delete model.metrics.confusion;
for (const taskId of protectedIds) delete research.difficulty[taskId];
for (const result of research.validation.results) {
  // Pixel crops and element IDs are evaluator evidence, never public test metadata.
  delete result.raster;
}
if (research.counterfactuals?.cases) {
  research.counterfactuals.cases = research.counterfactuals.cases.filter((entry) => !protectedIds.has(entry.task_id));
}
const publicCounterfactuals = counterfactuals.filter((entry) => !protectedIds.has(entry.task_id));

// ---------------------------------------------------------------------------
// Copy images
// ---------------------------------------------------------------------------
ensure(join(publicDir, "tasks"));
ensure(join(publicDir, "scenarios"));
ensure(join(publicDir, "charts"));
ensure(join(publicDir, "inputs", "tasks"));

for (const task of tasks) {
  writeFileSync(join(publicDir, "inputs", "tasks", `${task.taskId}.json`), JSON.stringify({
    task_id: task.taskId, image: `/tasks/${task.taskId}.png`, question: task.question,
    options: task.options, family: task.family, split: task.split,
  }, null, 2));
}

for (const task of tasks) {
  const source = join(scenariosDir, task.scenarioId, "image.png");
  if (existsSync(source)) copyFileSync(source, join(publicDir, "tasks", `${task.taskId}.png`));
}

for (const scenario of scenarios) {
  const source = join(scenariosDir, scenario.scenarioId, "image.png");
  if (existsSync(source)) copyFileSync(source, join(publicDir, "scenarios", `${scenario.scenarioId}.png`));
}

const chartsDir = join(reportDir, "charts");
if (existsSync(chartsDir)) {
  for (const name of readdirSync(chartsDir)) {
    if (name.endsWith(".png")) copyFileSync(join(chartsDir, name), join(publicDir, "charts", name));
  }
}
ensure(join(publicDir, "reports"));
for (const name of ["metrics.json", "predictions.csv", "predictions.jsonl", "validation.json", "counterfactuals.json", "failures.json", "benchmark_manifest.json", "split-manifest.json", "review-queue.json", "research.html"]) {
  const source = join(reportDir, "public", name);
  if (!existsSync(source)) throw new Error(`Missing public release artifact: ${name}`);
  copyFileSync(source, join(publicDir, "reports", name));
}

// ---------------------------------------------------------------------------
// Write the data module
// ---------------------------------------------------------------------------
ensure(outDir);

const summary = {
  taskCount: tasks.length,
  scenarioCount: scenarios.length,
  families: countBy(tasks, (t) => t.family),
  difficulties: countBy(tasks, (t) => t.difficulty),
  layouts: countBy(tasks, (t) => t.layout),
  themes: countBy(tasks, (t) => t.theme),
  resolutions: countBy(tasks, (t) => t.resolution),
  crossPanel: tasks.filter((t) => t.crossPanel).length,
  singlePanel: tasks.filter((t) => !t.crossPanel).length,
  generatedAt: new Date().toISOString(),
};

const publicData = {
      summary,
      tasks,
      scenarios,
      models,
      validation,
      mutations,
      counterfactuals: publicCounterfactuals,
      generation,
      research,
      benchmark: readJson(join(reportDir, "benchmark_manifest.json")),
      activeRunId: report.run_id,
      frontier: report.frontier,
      frontierRuns: report.frontier_runs ?? [],
      history: readJson(join(reportDir, "history.json")),
};
validatePublicData(publicData);
writeFileSync(join(outDir, "dataset.json"), JSON.stringify(publicData, null, 2));

console.log(
  `prepare-data: ${tasks.length} tasks, ${scenarios.length} scenarios, ${models.length} models, ` +
    `${Object.keys(summary.families).length} families` +
    (research ? `, research bundle present` : `, no research bundle`),
);
