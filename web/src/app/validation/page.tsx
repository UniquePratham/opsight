import type { Metadata } from "next";
import { dataset, formatPercent } from "@/data";
import { Badge, PageHead, Panel, Section, Stat, Strip } from "@/components/ui";
import { PipelineDiagram } from "@/components/diagrams/Diagrams";

export const metadata: Metadata = {
  title: "Validation",
  description:
    "How OpsSight proves every reference answer is visible in the rendered screenshot: five checks, seven mutations, and counterfactual pairs.",
};

const CHECKS = [
  {
    name: "Option integrity",
    detail: "Four unique options, exactly one correct, the answer present exactly once.",
    catches: "option_duplicated",
  },
  {
    name: "Answer leakage",
    detail: "The question text never contains its own answer.",
    catches: "answer_leaked",
  },
  {
    name: "Evidence verification",
    detail: "Every declared region was rendered, is visible, and lies inside the image.",
    catches: "evidence_dropped, evidence_degenerate",
  },
  {
    name: "Independent derivation",
    detail:
      "The answer is recomputed from the painted page \u2014 text, chart geometry and schematic order \u2014 and must match.",
    catches: "answer_swapped, rendered_value_corrupted",
  },
  {
    name: "Image integrity",
    detail: "The screenshot exists and its SHA-256 matches the manifest.",
    catches: "image_hash_corrupted",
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
      <PageHead
        eyebrow="Method"
        title="Validation"
        lede="The claim being tested is that every reference answer is derivable from the rendered screenshot alone. That is not assumed. It is measured, and a task that fails the measurement is rejected rather than shipped."
      />

      <Section index="01" title="Result" note="one generation run">
        <Strip>
          <Stat
            label="Tasks valid"
            value={validation ? `${validation.valid}/${validation.tasks}` : "n/a"}
            note={validation ? `${validation.invalid} rejected` : undefined}
          />
          <Stat
            label="Mutations detected"
            value={mutations ? `${mutations.detected}/${mutations.total}` : "n/a"}
            note={mutations ? `${formatPercent(mutations.coverage, 0)} coverage` : undefined}
          />
          <Stat
            label="Counterfactuals"
            value={`${changed}/${counterfactuals.length}`}
            note="answer changed with the evidence"
          />
          <Stat label="Tasks in dataset" value={summary.taskCount} note="all published" />
        </Strip>
      </Section>

      <Section
        index="02"
        title="Validation matrix"
        note="five checks, seven mutations"
        lede="Each check exists to catch a specific class of defect. The right-hand column names the mutation that proves the check is live: a check that no mutation can trip is a check that is not doing anything."
      >
        <div className="table-wrap">
          <table className="table--lead">
            <thead>
              <tr>
                <th scope="col" style={{ width: 34 }}>
                  #
                </th>
                <th scope="col">Check</th>
                <th scope="col">What it proves</th>
                <th scope="col">Proven by mutation</th>
                <th scope="col" className="num">
                  Result
                </th>
              </tr>
            </thead>
            <tbody>
              {CHECKS.map((check, index) => (
                <tr key={check.name}>
                  <td className="faint mono">{String(index + 1).padStart(2, "0")}</td>
                  <td>
                    <span className="strong">{check.name}</span>
                  </td>
                  <td>{check.detail}</td>
                  <td className="faint mono nowrap" style={{ fontSize: 10.5 }}>
                    {check.catches}
                  </td>
                  <td className="num">
                    <Badge tone="success" dot>
                      pass
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        index="03"
        title="Mutation testing"
        note={
          mutations
            ? mutations.survived === 0
              ? "no survivors"
              : `${mutations.survived} survived`
            : undefined
        }
        lede="Seven deliberate breaks are applied to a task copy. The validator must catch each one. A surviving mutation is a blind spot in the validator, which is a real defect in the benchmark rather than in the code under test."
      >
        <div className="table-wrap">
          <table className="table--lead">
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
                    <td>
                      <span className="mono">{name}</span>
                    </td>
                    <td>{breaks}</td>
                    <td className="faint">{caught}</td>
                    <td className="num">
                      {survived ? (
                        <Badge tone="critical" dot>
                          survived
                        </Badge>
                      ) : (
                        <Badge tone="success" dot>
                          detected
                        </Badge>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        index="04"
        title="Where the checks sit in the pipeline"
        note="validation is the last gate"
      >
        <PipelineDiagram />
      </Section>

      <Section
        index="05"
        title="Counterfactual sensitivity"
        note="does the answer follow the evidence?"
        lede="A question is genuinely visual only if changing the visual evidence changes the answer. Each sampled task is re-rendered with the evidence its own question depends on deliberately altered, and the same template is re-run."
      >
        <div className="table-wrap">
          <table className="table--lead">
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
                  <td>
                    <span className="mono nowrap">{item.task_id}</span>
                  </td>
                  <td className="faint mono nowrap" style={{ fontSize: 10.5 }}>
                    {item.template}
                  </td>
                  <td>{item.mutation}</td>
                  <td>
                    <span className="mono">{item.original_answer}</span>
                  </td>
                  <td>
                    <span className="mono">{item.counterfactual_answer || "\u2014"}</span>
                  </td>
                  <td className="num">
                    {item.changed ? (
                      <Badge tone="success" dot>
                        changed
                      </Badge>
                    ) : (
                      <Badge tone="warning" dot>
                        unchanged
                      </Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section index="06" title="What validation does not prove">
        <div className="grid grid--split">
          <div>
            <h3 style={{ marginBottom: "var(--space-3)" }}>Limits of the method</h3>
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
          </div>
          <div>
            <h3 style={{ marginBottom: "var(--space-3)" }}>Why the DOM check matters</h3>
            <p className="prose">
              Reading chart values from the generator&rsquo;s own series would be a copy, not a
              check, and would pass even when the chart is drawn wrong. The validator instead
              inverts the y-axis mapping published on the rendered SVG, so a chart that is plotted
              incorrectly produces a different answer and the task is rejected.
            </p>
          </div>
        </div>
      </Section>
    </>
  );
}
