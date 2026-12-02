/**
 * Task assembly.
 *
 * The factory turns a scenario into a set of tasks. It guarantees:
 *
 *   - every family is attempted, and a family that cannot produce a well-posed question is
 *     skipped rather than faked;
 *   - options are shuffled with a reproducible stream, so option order carries no signal;
 *   - the task ID and public metadata never encode the answer;
 *   - exactly one option is correct.
 *
 * Ported from `src/opsight/questions/factory.py`.
 */

import type { SeedStream } from "./prng";
import {
  TEMPLATES_BY_FAMILY,
  TemplateRejected,
  renderTemplate,
  type TemplateContext,
} from "./templates";
import {
  FAMILIES,
  configHash,
  scenarioView,
  type EvidenceRegion,
  type EvidenceSpec,
  type Family,
  type Scenario,
  type TaskPackage,
} from "./types";

export type FactoryResult = {
  packages: TaskPackage[];
  rejected: Array<{ template: string; reason: string }>;
};

export type PaintedElement = {
  bbox: [number, number, number, number];
  visible: boolean;
  /** Text content as painted, for text and node elements. */
  text?: string;
};

export type PaintedChart = {
  /** Series label (equipment id) -> painted y coordinates, in SVG space. */
  series: Record<string, number[]>;
  axis: { yMin: number; yMax: number; plotTop: number; plotHeight: number };
};

export type RenderManifest = {
  scenarioId: string;
  /** Element ID -> what was painted. */
  elements: Map<string, PaintedElement>;
  chartKinds: Record<string, string>;
  /** Chart element ID -> the geometry published on the rendered SVG. */
  charts?: Record<string, PaintedChart>;
};

function shuffleOptions(stream: SeedStream, correct: string, distractors: string[]): string[] {
  const options = [correct, ...distractors];
  stream.shuffle(options);
  return options;
}

function resolveEvidence(manifest: RenderManifest, specs: EvidenceSpec[]): EvidenceRegion[] {
  const regions: EvidenceRegion[] = [];
  for (const spec of specs) {
    const element = manifest.elements.get(spec.elementId);
    if (!element) throw new TemplateRejected(`evidence element ${spec.elementId} was not rendered`);
    if (!element.visible) throw new TemplateRejected(`evidence element ${spec.elementId} is not visible`);
    regions.push({
      elementId: spec.elementId,
      description: spec.description,
      bboxNormalized: element.bbox,
    });
  }
  return regions;
}

/**
 * Build up to `tasksPerScenario` tasks, one per distinct family where possible.
 *
 * `templates` pins the candidate set to specific template names, which is what the
 * counterfactual check needs: it must re-run the *same* template against mutated evidence.
 */
export function buildTasks(
  scenario: Scenario,
  manifest: RenderManifest,
  options: {
    tasksPerScenario?: number;
    families?: readonly Family[];
    templates?: readonly string[];
    startIndex?: number;
    stream: SeedStream;
  },
): FactoryResult {
  const tasksPerScenario = options.tasksPerScenario ?? 3;
  const startIndex = options.startIndex ?? 1;
  const view = scenarioView(scenario);
  const stream = options.stream;
  const wanted = options.families ?? FAMILIES;

  // Order families by a shuffled stream so a scenario does not always lead with OCR.
  const familyOrder = stream.shuffle([...wanted]);

  const packages: TaskPackage[] = [];
  const rejected: Array<{ template: string; reason: string }> = [];
  const usedTemplates = new Set<string>();

  for (const family of familyOrder) {
    if (packages.length >= tasksPerScenario) break;
    let candidates = (TEMPLATES_BY_FAMILY[family] ?? []).filter((t) => !usedTemplates.has(t.name));
    if (options.templates) {
      candidates = candidates.filter((t) => options.templates!.includes(t.name));
    }
    stream.shuffle(candidates);

    for (const template of candidates) {
      if (packages.length >= tasksPerScenario) break;
      const context: TemplateContext = {
        view,
        stream: stream.fork(template.name),
        scenarioId: scenario.scenarioId,
        taskIndex: startIndex + packages.length,
        renderedElements: new Set(manifest.elements.keys()),
        renderedChartKinds: manifest.chartKinds,
      };
      try {
        const output = renderTemplate(template, context);
        const options4 = shuffleOptions(
          stream.fork(`options:${template.name}`),
          output.correctAnswer,
          output.distractors,
        );
        if (options4.length !== 4) {
          throw new TemplateRejected(`${template.name} produced ${options4.length} options, expected 4`);
        }
        if (options4.filter((o) => o === output.correctAnswer).length !== 1) {
          throw new TemplateRejected(`${template.name} produced an ambiguous option set`);
        }
        const evidence = resolveEvidence(manifest, output.evidence);
        const taskId = `${scenario.scenarioId}-T${String(startIndex + packages.length).padStart(2, "0")}`;

        packages.push({
          task: {
            taskId,
            scenarioId: scenario.scenarioId,
            family: template.family,
            template: template.name,
            question: output.question,
            options: options4,
            difficulty: output.difficulty,
            layout: scenario.layout,
            theme: scenario.theme,
            complexity: scenario.complexity,
            resolution: scenario.resolution,
            requiresCrossPanel: output.requiresCrossPanel || template.requiresCrossPanel,
          },
          groundTruth: {
            taskId,
            scenarioId: scenario.scenarioId,
            correctAnswer: output.correctAnswer,
            calculationTrace: output.trace,
            difficulty: output.difficulty,
            family: template.family,
            template: template.name,
            validated: false,
            validationNotes: [],
          },
          evidence,
          seed: scenario.seed,
          configHash: configHash(scenario),
          timestamp: scenario.timestamp,
        });
        usedTemplates.add(template.name);
        break;
      } catch (error) {
        if (error instanceof TemplateRejected) {
          rejected.push({ template: template.name, reason: error.message });
          continue;
        }
        throw error;
      }
    }
  }

  return { packages, rejected };
}
