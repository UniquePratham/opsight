const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");
require.extensions[".ts"] = (module, filename) => {
  const source = fs.readFileSync(filename, "utf8");
  module._compile(ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022}}).outputText, filename);
};
const { recomputeAnswer, validateTask } = require("../src/lib/opsight/validation.ts");
const { scenarioView } = require("../src/lib/opsight/types.ts");
const { generateScenario } = require("../src/lib/opsight/generator.ts");

function camel(value) {
  if (Array.isArray(value)) return value.map(camel);
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([key, item]) => [key.replace(/_([a-z])/g, (_, c) => c.toUpperCase()), camel(item)]));
  return value;
}

const fixtures = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const results = [];
for (const fixture of fixtures) {
  const scenario = camel(fixture.scenario);
  const manifest = {scenarioId: scenario.scenarioId, elements: new Map(), chartKinds: {}, charts: {}};
  for (const element of fixture.manifest.elements) {
    manifest.elements.set(element.element_id, {bbox: element.bbox_normalized, text: element.text, visible: element.visible});
    if (element.kind === "chart" && element.chart_axis) {
      manifest.chartKinds[element.element_id] = element.chart_kind;
      const axis = camel(element.chart_axis);
      manifest.charts[element.element_id] = {axis, series: Object.fromEntries(element.chart_series.map((series) => [series.label,
        series.value != null ? [axis.plotTop + axis.plotHeight * (1 - (series.value - axis.yMin)/(axis.yMax - axis.yMin))] : series.points.map((p) => p[1])]))};
    }
  }
  for (const record of fixture.packages) {
    const pkg = {task: camel(record.task), groundTruth: camel(record.ground_truth), evidence: camel(record.evidence.evidence_regions), seed: fixture.scenario.seed};
    let answer, error;
    try { answer = recomputeAnswer(pkg, scenarioView(scenario)); } catch (e) { error = e.message; }
    const validation = validateTask(pkg, scenario, manifest);
    results.push({task_id: record.task.task_id, answer, error, valid: validation.valid, checks: validation.checks});
  }
}
const request = {scenarioId: "PARITY-SEED", seed: 42, layout: "grid", theme: "dark", complexity: "moderate", resolution: {width:1440,height:900}, injectAnomaly: true};
const first = generateScenario(request);
const second = generateScenario(request);
fs.writeFileSync(process.argv[3], JSON.stringify({results, studio_reproducible: JSON.stringify(first) === JSON.stringify(second), seeded_scenario: first}, null, 2));
