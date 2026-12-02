import type { Metadata } from "next";
import { dataset, formatPercent } from "@/data";
import { Badge, Panel, Section, Stat, StatStrip } from "@/components/ui";
import { PipelineDiagram } from "@/components/diagrams/Diagrams";
import { Reveal } from "@/components/motion/Reveal";

export const metadata: Metadata = {
  title: "Validation",
  description:
    "How OpsSight proves every reference answer is visible in the rendered screenshot: five checks, seven mutations, and counterfactual pairs.",
};

const CHECKS = [
  {
    name: "Option integrity",
    detail: "Four unique options, exactly one correct, the answer present exactly once.",
  },
  {
    name: "No leakage",
    detail: "The question text never contains its own answer.",
  },
  {
    name: "Evidence regions",
    detail: "Every declared region was rendered, is visible, and lies inside the image.",
  },
  {
    name: "DOM re-derivation",
    detail:
      "The answer is recomputed from the painted page \u2014 text, chart geometry and schematic order \u2014 and must match.",
  },
  {
    name: "Image integrity",
    detail: "The screenshot exists and its SHA-256 matches the manifest.",
  },
];

const MUTATIONS = [
  ["answer_swapped", "Reference answer replaced with a distractor", "DOM re-derivation"],
  ["option_duplicated", "One option duplicated", "Option integrity"],
  ["answer_leaked", "Answer appended to the question", "Leakage check"],
  ["evidence_dropped", "All evidence regions removed", "Evidence check"],
  ["evidence_degenerate", "Every bounding box collapsed to zero area", "Bounding-box check"],
  ["image_hash_corrupted", "Recorded hash corrupted", "Hash check"],
  ["rendered_value_corrupted", "Painted evidence changed", "DOM re-derivation"],
];

export default function ValidationPage() {
  const { validation, mutations, counterfactuals, summary } = dataset;
  const changed = counterfactuals.filter((item) => item.changed).length;

  return (
    <>
      <header style={{ marginBottom: 28 }}>
        <p className="eyebrow">Method</p>
        <h1 style={{ margin: "8px 0 12px" }}>Validation</h1>
        <p className="lede">
          The claim being tested is that every reference answer is derivable from the rendered
          screenshot alone. That is not assumed. It is measured, and a task that fails the
          measurement is rejected rather than shipped.
        </p>
      </header>

      <StatStrip>
        <Stat
          label="Tasks valid"
          value={validation ? `${validation.valid} / ${validation.tasks}` : "n/a"}
          note={validation ? `${validation.invalid} rejected` : undefined}
        />
        <Stat
          label="Mutations detected"
          value={mutations ? `${mutations.detected} / ${mutations.total}` : "n/a"}
          note={mutations ? `${formatPercent(mutations.coverage, 0)} coverage` : undefined}
        />
        <Stat
          label="Counterfactuals"
          value={`${changed} / ${counterfactuals.length}`}
          note="answer changed with the evidence"
        />
        <Stat label="Tasks in dataset" value={String(summary.taskCount)} />
      </StatStrip>

      <Section title="The five checks">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Check</th>
                <th scope="col">What it proves</th>
              </tr>
            </thead>
            <tbody>
              {CHECKS.map((check) => (
                <tr key={check.name}>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <Badge tone="ok">pass</Badge> <span style={{ marginLeft: 8 }}>{check.name}</span>
                  </td>
                  <td className="muted">{check.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Where the checks sit in the pipeline">
        <Reveal>
          <PipelineDiagram />
        </Reveal>
      </Section>

      <Section
        title="Mutation testing"
        aside={
          mutations ? (
            <span className="dim">
              {mutations.survived === 0
                ? "no survivors"
                : `${mutations.survived} survived`}
            </span>
          ) : undefined
        }
      >
        <p className="muted" style={{ marginBottom: 16, fontSize: 13, maxWidth: "72ch" }}>
          Seven deliberate breaks are applied to a task copy. The validator must catch each
          one. A surviving mutation is a blind spot in the validator, which is a real defect in
          the benchmark rather than in the code under test.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Mutation</th>
                <th scope="col">What it breaks</th>
                <th scope="col">Caught by</th>
                <th scope="col" className="num">
                  Result
                </th>
              </tr>
            </thead>
            <tbody>
              {MUTATIONS.map(([name, breaks, caught]) => {
                const survived = mutations?.survivors.includes(name);
                return (
                  <tr key={name}>
                    <td className="mono">{name}</td>
                    <td className="muted">{breaks}</td>
                    <td className="dim">{caught}</td>
                    <td className="num">
                      {survived ? <Badge tone="bad">survived</Badge> : <Badge tone="ok">detected</Badge>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Counterfactual sensitivity">
        <p className="muted" style={{ marginBottom: 16, fontSize: 13, maxWidth: "72ch" }}>
          A question is genuinely visual only if changing the visual evidence changes the
          answer. Each sampled task is re-rendered with the evidence its own question depends on
          deliberately altered, and the same template is re-run.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Task</th>
                <th scope="col">Template</th>
                <th scope="col">Mutation</th>
                <th scope="col">Original</th>
                <th scope="col">Counterfactual</th>
                <th scope="col" className="num">
                  Result
                </th>
              </tr>
            </thead>
            <tbody>
              {counterfactuals.map((item) => (
                <tr key={item.task_id}>
                  <td className="mono">{item.task_id}</td>
                  <td className="mono dim">{item.template}</td>
                  <td className="muted">{item.mutation}</td>
                  <td className="mono">{item.original_answer}</td>
                  <td className="mono">{item.counterfactual_answer || "\u2014"}</td>
                  <td className="num">
                    {item.changed ? (
                      <Badge tone="ok">changed</Badge>
                    ) : (
                      <Badge tone="warn">unchanged</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="What validation does not prove">
        <div className="grid-2">
          <Panel title="Limits of the method">
            <ul className="trace">
              <li>
                It does not prove the question is interesting. A trivially easy question can be
                perfectly valid; difficulty is a separate axis.
              </li>
              <li>
                It does not prove the question is unambiguous to a human reader. It proves the
                answer is unique under the oracle&rsquo;s definition.
              </li>
              <li>
                It does not prove the screenshot is legible at every resolution. Legibility is
                measured indirectly: if a value cannot be read back from the DOM, the task is
                rejected.
              </li>
            </ul>
          </Panel>
          <Panel title="Why the DOM check matters">
            <p className="muted" style={{ fontSize: 13 }}>
              Reading chart values from the generator&rsquo;s own series would be a copy, not a
              check, and would pass even when the chart is drawn wrong. The validator instead
              inverts the y-axis mapping published on the rendered SVG, so a chart that is
              plotted incorrectly produces a different answer and the task is rejected.
            </p>
          </Panel>
        </div>
      </Section>
    </>
  );
}
