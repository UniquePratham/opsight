import type { Metadata } from "next";
import { dataset, familyLabel, familyShort, formatPercent } from "@/data";
import { Badge, PageHead, Panel, Section, Stat, Strip } from "@/components/ui";
import { PipelineDiagram } from "@/components/diagrams/Diagrams";

export const metadata: Metadata = {
  title: "Validation",
  description:
    "Executed validation checks, screenshot evidence heuristics, mutation tests and counterfactual pairs.",
};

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
  const { validation, mutations, counterfactuals, summary, research } = dataset;
  const changed = counterfactuals.filter((item) => item.changed).length;

  const cf = research?.counterfactuals?.statistics;
  const review = research?.review;
  const splits = research?.dataset.splits;
  const checks = research?.validation.checks ?? [];
  const executedRegistry = research?.validation.registry ?? [];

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
            value={
              research
                ? `${research.validation.valid}/${research.validation.tasks}`
                : validation
                  ? `${validation.valid}/${validation.tasks}`
                  : "n/a"
            }
            note={
              research
                ? `${research.validation.invalid} rejected`
                : validation
                  ? `${validation.invalid} rejected`
                  : undefined
            }
          />
          <Stat
            label="Mutations detected"
            value={mutations ? `${mutations.detected}/${mutations.total}` : "n/a"}
            note={mutations ? `${formatPercent(mutations.coverage, 0)} coverage` : undefined}
          />
          <Stat
            label="Counterfactuals"
            value={
              cf
                ? `${cf.answer_changing_succeeded + cf.answer_invariant_succeeded}/${cf.total}`
                : `${changed}/${counterfactuals.length}`
            }
            note={cf ? "both directions" : "answer changed with the evidence"}
          />
          <Stat
            label="Checks per task"
            value={checks.length || 5}
            note={research ? `${research.validation.review_required} tasks flagged for review` : undefined}
            small
          />
        </Strip>
      </Section>

      {splits ? (
        <Section
          index="02"
          title="Dataset splits"
          note="assigned by scenario, not by task"
          lede="Splits are grouped by scenario, so questions about one dashboard stay together. Layouts are shared across splits; no layout-disjoint generalization claim is made. Historical test references were previously disclosed and are now withheld from the public export."
        >
          <div className="table-wrap">
            <table className="table--lead">
              <thead>
                <tr>
                  <th scope="col">Split</th>
                  <th scope="col" className="num">
                    Tasks
                  </th>
                  <th scope="col" className="num">
                    Scenarios
                  </th>
                  <th scope="col">Families</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(splits).map(([name, entry]) => (
                  <tr key={name}>
                    <td>
                      <span className="mono strong">{name}</span>
                    </td>
                    <td className="num">{entry.tasks}</td>
                    <td className="num">{entry.scenarios}</td>
                    <td className="faint" style={{ fontSize: 10.5 }}>
                      {Object.entries(entry.families)
                        .map(([family, count]) => `${familyShort(family)} ${count}`)
                        .join(" \u00b7 ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      ) : null}

      {cf ? (
        <Section
          index="03"
          title="Counterfactual sensitivity"
          note="both directions, per family"
          lede="A question is genuinely visual only if changing the evidence it reads changes the answer, and changing evidence it does not read leaves the answer alone. A one-sided test cannot distinguish a question that reads its evidence from one that merely correlates with it."
        >
          <Strip>
            <Stat
              label="Answer-changing"
              value={`${cf.answer_changing_succeeded}/${cf.answer_changing_requested}`}
              note={cf.answer_changing_rate !== null ? formatPercent(cf.answer_changing_rate, 0) : undefined}
            />
            <Stat
              label="Answer-invariant"
              value={`${cf.answer_invariant_succeeded}/${cf.answer_invariant_requested}`}
              note={cf.answer_invariant_rate !== null ? formatPercent(cf.answer_invariant_rate, 0) : undefined}
            />
            <Stat label="Invalid mutations" value={cf.invalid} note="never counted as success" />
            <Stat label="Failed" value={cf.failed} note="valid task, wrong behaviour" />
            <Stat label="Exhausted" value={cf.exhausted} note="no valid mutation found" />
          </Strip>

          <div className="table-wrap" style={{ marginTop: "var(--space-5)" }}>
            <table className="table--lead">
              <thead>
                <tr>
                  <th scope="col">Family</th>
                  <th scope="col" className="num">
                    Changing
                  </th>
                  <th scope="col" className="num">
                    Invariant
                  </th>
                  <th scope="col" className="num">
                    Invalid
                  </th>
                  <th scope="col" className="num">
                    Failed
                  </th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(cf.by_family).map(([family, entry]) => (
                  <tr key={family}>
                    <td>{familyLabel(family)}</td>
                    <td className="num">
                      {entry.answer_changing_succeeded}/{entry.answer_changing_requested}
                    </td>
                    <td className="num">
                      {entry.answer_invariant_succeeded}/{entry.answer_invariant_requested}
                    </td>
                    <td className="num faint">{entry.invalid}</td>
                    <td className="num faint">{entry.failed}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      ) : null}

      {review ? (
        <Section
          index="04"
          title="Human review"
          note={`${review.reviewed} of ${review.total_tasks} reviewed`}
          lede="A reviewer inspects the screenshot, question, options, reference answer and evidence crops, then records a decision. A reviewer cannot change a reference answer: a wrong answer is fixed by correcting the scenario or the oracle, which keeps the task reproducible from its seed."
        >
          <Strip>
            <Stat
              label="Reviewed"
              value={`${review.reviewed}/${review.total_tasks}`}
              note={review.coverage !== null ? formatPercent(review.coverage, 1) : undefined}
            />
            <Stat label="Approved" value={review.approved} />
            <Stat label="Flagged" value={review.flagged} note="ambiguity, legibility or evidence" />
            <Stat label="Rejected" value={review.rejected} />
            <Stat
              label="Acceptance"
              value={review.acceptance_rate !== null ? formatPercent(review.acceptance_rate, 1) : "n/a"}
              note={review.reviewed === 0 ? "no reviews recorded yet" : undefined}
            />
          </Strip>
          {research?.flagged_review ? (
            <div style={{ marginTop: "var(--space-5)" }}>
              <h3 className="axis-label">Flagged-task review</h3>
              <p className="prose">
                Every task the audit flagged was reviewed as a separate, targeted pack. This is a
                review of the {research.flagged_review.total_tasks} flagged cases, not of the whole
                dataset, and it is reported separately for that reason.
              </p>
              <Strip>
                <Stat
                  label="Flagged cases reviewed"
                  value={`${research.flagged_review.reviewed}/${research.flagged_review.total_tasks}`}
                />
                <Stat label="Approved" value={research.flagged_review.approved} />
                <Stat label="Still flagged" value={research.flagged_review.flagged} note="needs a human" />
                <Stat
                  label="Acceptance"
                  value={
                    research.flagged_review.acceptance_rate !== null
                      ? formatPercent(research.flagged_review.acceptance_rate, 1)
                      : "n/a"
                  }
                />
              </Strip>
              <p className="chart__caption">
                Reviewer: {research.flagged_review.decisions} recorded decisions by a model
                inspection, not a human. The four still-flagged cases are the rejected tasks whose
                evidence crop also failed a raster check; they need a human to confirm the covered
                reading before any reuse.
              </p>
            </div>
          ) : null}
        </Section>
      ) : null}

      <Section index="05" title="Validation matrix" note={`${executedRegistry.length} registered checks`} lede="Results below come from per-task execution records. Raster checks flag obvious image defects; they do not establish OCR recovery or replace human legibility review.">
        <div className="table-wrap">
          <table className="table--lead">
            <thead>
              <tr>
                <th scope="col" style={{ width: 34 }}>
                  #
                </th>
                <th scope="col">Check</th>
                <th scope="col">What it proves</th>
                <th scope="col">                Inputs / version</th>
                <th scope="col" className="num">
                  Result
                </th>
              </tr>
            </thead>
            <tbody>
              {executedRegistry.map((check, index) => (
                <tr key={check.id}>
                  <td className="faint mono">{String(index + 1).padStart(2, "0")}</td>
                  <td>
                    <span className="strong">{check.name}</span>
                  </td>
                  <td>{check.description}</td>
                  <td className="faint mono nowrap" style={{ fontSize: 10.5 }}>
                    {check.inputs.join(", ")} / {check.version}
                  </td>
                  <td className="num">
                    {Object.entries(research?.validation.check_summary[check.id] ?? {}).map(([result, count]) => (
                      <div key={result}><Badge tone={result === "passed" ? "success" : "warning"}>{count} {result.replace("_", " ")}</Badge></div>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        index="06"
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
        index="07"
        title="Where the checks sit in the pipeline"
        note="validation is the last gate"
      >
        <PipelineDiagram />
      </Section>

      <Section index="08" title="What validation does not prove">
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
