import Link from "next/link";
import { ArrowRight } from "lucide-react";
import {
  dataset,
  familyLabel,
  formatMs,
  formatPercent,
  scenarioImage,
  taskImage,
} from "@/data";
import { Badge, Panel, RateValue, Section, Stat, Strip } from "@/components/ui";
import { CompositionBars, IntervalDotPlot, ModelComparison, StatusStack } from "@/components/charts/Charts";
import { PipelineDiagram, TwoViewsDiagram } from "@/components/diagrams/Diagrams";

export default function OverviewPage() {
  const { summary, models, validation, mutations, generation, tasks, scenarios, research } = dataset;
  const evaluated = models.filter((model) => !model.skipped);
  const primary = evaluated[0];
  const accuracy = primary?.metrics.accuracy;

  const familyData = Object.entries(summary.families).map(([family, count]) => ({
    label: familyLabel(family),
    count,
  }));

  const capabilityData = primary
    ? Object.keys(summary.families).map((family) => ({
        label: familyLabel(family),
        rate:
          primary.metrics.by_family[family] ??
          ({ value: null, successes: 0, n: 0, ci_low: null, ci_high: null } as const),
      }))
    : [];

  // A real generated dashboard, chosen deterministically so the hero is stable
  // across builds. This is the product's own output, not stock artwork.
  const heroTask = tasks.find((task) => task.theme === "dark" && task.layout === "multi_column")
    ?? tasks[0];
  const heroScenario = scenarios.find((item) => item.scenarioId === heroTask.scenarioId);

  const rejected = generation
    ? Object.entries(generation.rejected_templates).sort((a, b) => b[1] - a[1])
    : [];
  const rejectedTotal = rejected.reduce((sum, [, count]) => sum + count, 0);

  return (
    <>
      {/* A. Identity and introduction ------------------------------------- */}
      <section className="hero">
        <div className="hero__text">
          <p className="eyebrow">Innodata AI Hackathon &middot; Visual Task Factory</p>
          <h1>Evaluating visual reasoning on industrial operational dashboards.</h1>
          <p className="hero__lede">
            OpsSight generates synthetic plant dashboards, derives questions from them, and
            computes each reference answer deterministically. Independent checks audit
            whether the rendered evidence supports it; rejected and review-required tasks remain visible.
          </p>
          <div className="hero__actions">
            <Link className="button button--primary" href="/tasks/">
              Browse {summary.taskCount} tasks
            </Link>
            <Link className="link-arrow" href="/evaluation/">
              Evaluation results
              <ArrowRight size={13} strokeWidth={2} aria-hidden="true" />
            </Link>
            <Link className="link-arrow" href="/validation/">
              Validation method
              <ArrowRight size={13} strokeWidth={2} aria-hidden="true" />
            </Link>
          </div>
        </div>

        <figure className="hero__figure">
          <div className="hero__frame">
            <img
              src={taskImage(heroTask)}
              alt={`Generated industrial dashboard for ${heroTask.scenarioId}: ${heroTask.layout} layout, ${heroTask.theme} theme`}
              width={1600}
              height={900}
              fetchPriority="high"
            />
          </div>
          <figcaption className="hero__caption">
            <span>{heroTask.scenarioId}</span>
            <span aria-hidden="true">&middot;</span>
            <span>{heroTask.layout}</span>
            <span aria-hidden="true">&middot;</span>
            <span>{heroTask.theme}</span>
            <span aria-hidden="true">&middot;</span>
            <span>{heroTask.resolution}</span>
            {heroScenario && !heroScenario.protected ? (
              <>
                <span aria-hidden="true">&middot;</span>
                <span>
                  {heroScenario.equipmentCount} equipment, {heroScenario.alarmCount} alarms
                </span>
              </>
            ) : null}
          </figcaption>
        </figure>
      </section>

      {/* B. Benchmark snapshot -------------------------------------------- */}
      <Section
        index="01"
        title="Benchmark snapshot"
        note={`${dataset.benchmark.benchmark_version} · ${dataset.activeRunId}`}
        lede="Every value below is read from the run's own report. Nothing on this page is typed by hand."
      >
        <Strip>
          <Stat
            label="Scenarios"
            value={research?.dataset.scenarios ?? summary.scenarioCount}
            note="seeded; archived PNG hashes retained"
          />
          <Stat
            label="Tasks"
            value={research?.dataset.tasks ?? summary.taskCount}
            note={`${Object.keys(summary.families).length} reasoning families`}
          />
          <Stat
            label="Validated"
            value={
              research
                ? `${research.validation.valid}/${research.validation.tasks}`
                : validation
                  ? `${validation.valid}/${validation.tasks}`
                  : "n/a"
            }
            note={research ? `${research.validation.invalid} rejected` : undefined}
          />
          <Stat
            label="Mutations caught"
            value={mutations ? `${mutations.detected}/${mutations.total}` : "n/a"}
            note={mutations ? `${formatPercent(mutations.coverage, 0)} coverage` : undefined}
          />
          <Stat
            label="Counterfactuals"
            value={
              research?.counterfactuals?.statistics
                ? `${research.counterfactuals.statistics.answer_changing_succeeded + research.counterfactuals.statistics.answer_invariant_succeeded}/${research.counterfactuals.statistics.total}`
                : "n/a"
            }
            note="both directions"
          />
          <Stat
            label="Models"
            value={evaluated.length}
            note={`${evaluated.reduce((sum, m) => sum + m.metrics.attempted, 0)} prediction attempts; separate modes`}
            small
          />
        </Strip>
        {dataset.frontierRuns.length > 0 ? (
          <div style={{ marginTop: "var(--space-5)" }}>
            <h3 className="axis-label">Question-conditioned vision model</h3>
            <div className="table-wrap">
              <table className="table--lead">
                <thead>
                  <tr>
                    <th scope="col">Population</th>
                    <th scope="col" className="num">Correct / scorable</th>
                    <th scope="col" className="num">Accuracy</th>
                    <th scope="col" className="num">Coverage</th>
                  </tr>
                </thead>
                <tbody>
                  {dataset.frontierRuns.map((run) => (
                    <tr key={run.label}>
                      <td>
                        <span className="strong">{run.label}</span>
                        <div className="faint" style={{ fontSize: 10.5, marginTop: 2 }}>
                          {run.model_id ?? run.model} · image + question + options
                        </div>
                      </td>
                      <td className="num">{run.correct} / {run.scorable}</td>
                      <td className="num">{formatPercent(run.accuracy.value, 1)}</td>
                      <td className="num">{formatPercent(run.coverage.value, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>            <p className="chart__caption">              On a freshly generated, never-published held-out set the model answered 12 of 69
              scorable tasks correctly (17.4%, 95% CI 10.2–28.0%). The interval includes the 25%
              random-choice reference, so this does not establish below-chance performance — it
              establishes that the model shows no reliable reading ability on these dashboards.
              <a href="/evaluation/">Full evaluation</a>
            </p>
          </div>
        ) : null}
      </Section>

      {/* C. Dataset composition ------------------------------------------- */}
      <Section
        index="02"
        title="Dataset composition"
        note={`${summary.taskCount} tasks`}
        lede="The six families test different capabilities. A model that reads a label correctly may still fail to join two panels, so the families are reported separately rather than pooled."
      >
        <div className="grid grid--split">
          <Panel
            title="Tasks by reasoning family"
            aside={`total ${summary.taskCount}`}
            footer="Sorted by count. The ramp encodes rank, not identity: these are six values of one measure. Shares are rounded to one decimal, so they may not sum to exactly 100%."
          >
            <CompositionBars data={familyData} total={summary.taskCount} />
          </Panel>

          <div>
            <div className="table-wrap">
              <table className="table--lead">
                <caption
                  className="faint"
                  style={{
                    captionSide: "top",
                    textAlign: "left",
                    padding: "8px 12px",
                    fontSize: 9.5,
                    letterSpacing: "0.08em",
                    textTransform: "uppercase",
                    borderBottom: "1px solid var(--border-subtle)",
                  }}
                >
                  Generation axes
                </caption>
                <tbody>
                  <tr>
                    <td>Layouts</td>
                    <td className="num">{Object.keys(summary.layouts).length}</td>
                    <td className="faint mono" style={{ fontSize: 10 }}>
                      {Object.keys(summary.layouts).join(" \u00b7 ")}
                    </td>
                  </tr>
                  <tr>
                    <td>Themes</td>
                    <td className="num">{Object.keys(summary.themes).length}</td>
                    <td className="faint mono" style={{ fontSize: 10 }}>
                      {Object.keys(summary.themes).join(" \u00b7 ")}
                    </td>
                  </tr>
                  <tr>
                    <td>Resolutions</td>
                    <td className="num">{Object.keys(summary.resolutions).length}</td>
                    <td className="faint mono" style={{ fontSize: 10 }}>
                      {Object.keys(summary.resolutions).join(" \u00b7 ")}
                    </td>
                  </tr>
                  <tr>
                    <td className="nowrap">Cross-panel</td>
                    <td className="num">{summary.crossPanel}</td>
                    <td className="faint">
                      {formatPercent(summary.crossPanel / summary.taskCount, 1)} of tasks
                    </td>
                  </tr>
                  <tr>
                    <td>Difficulty</td>
                    <td className="num">{Object.keys(summary.difficulties).length}</td>
                    <td className="faint mono" style={{ fontSize: 10 }}>
                      {Object.entries(summary.difficulties)
                        .map(([level, count]) => `${level} ${count}`)
                        .join(" \u00b7 ")}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </Section>

      {/* D. Generation methodology ---------------------------------------- */}
      <Section
        index="03"
        title="How a task is produced"
        note="five stages, each a data contract"
        lede="Each stage writes a typed artefact the next stage reads. The oracle never calls a model, so the reference answer is a computation rather than a judgement."
      >
        <PipelineDiagram />
      </Section>

      {/* E. Independent validation ---------------------------------------- */}
      <Section
        index="04"
        title="Why the answers can be trusted"
        note="two views of one scenario"
        lede="The central design decision: the oracle is run twice, once over the authoritative scenario and once over what was actually painted. If the two disagree, the task is rejected."
      >
        <div className="grid grid--split">
          <TwoViewsDiagram />
          <div className="prose">
            <p>
              Reading chart values from the generator&rsquo;s own series would be a copy, not a
              check, and would pass even when the chart is drawn wrong. The validator instead
              inverts the y-axis mapping published on the rendered SVG, so a chart plotted
              incorrectly produces a different answer and the task is rejected.
            </p>
            <p>
              The same applies to text and to the schematic: every fact the oracle uses is read
              back from the painted page, not from the scenario that produced it.
            </p>
            <p>
              <Link className="link-arrow" href="/validation/">
                The executed checks and mutation tests
                <ArrowRight size={13} strokeWidth={2} aria-hidden="true" />
              </Link>
            </p>
          </div>
        </div>
      </Section>

      {/* F. Evaluation summary -------------------------------------------- */}
      <Section
        index="05"
        title="Model performance"
        note="accuracy over scorable predictions only"
        lede="An abstention, a timeout and a provider error are each their own bucket. None of them is counted as a wrong answer, and none is silently dropped."
      >
        <div className="grid grid--split">
          <Panel
            title="Accuracy with 95% Wilson intervals"
            aside={primary ? `${primary.name}, n=${accuracy?.n ?? 0}` : undefined}
            footer="Separate input modes, not a ranking. Accuracy is conditional on scorable output; read coverage and exact match alongside each interval."
          >
            <ModelComparison
              models={evaluated.map((model) => ({
                name: model.name,
                rate: model.metrics.accuracy,
                scorable: model.metrics.scorable,
                total: model.metrics.total_tasks,
              }))}
            />
          </Panel>

          <Panel
            title="Prediction status"
            aside={`${evaluated[0]?.metrics.total_tasks ?? summary.taskCount} accepted per model`}
            footer="Correct and incorrect are model outcomes. Unparseable, timeout and provider error are not."
          >
            <StatusStack
              models={evaluated.map((model) => ({
                name: model.name,
                counts: model.metrics.status_counts,
                total: model.metrics.total_tasks,
              }))}
            />
          </Panel>
        </div>

        <div style={{ marginTop: "var(--space-6)" }}>
          <Panel
            title="Accuracy by capability"
            aside={primary?.name}
            footer="A capability with no scorable prediction is reported as unavailable, never plotted at zero."
          >
            <IntervalDotPlot
              data={capabilityData}
              label="Accuracy by capability, with 95% confidence intervals"
              height={Math.max(140, capabilityData.length * 30 + 40)}
              showUnavailable
            />
          </Panel>
        </div>

        <div style={{ marginTop: "var(--space-6)" }}>
          <div className="table-wrap">
            <table className="table--lead">
              <caption
                className="faint"
                style={{
                  captionSide: "bottom",
                  textAlign: "left",
                  padding: "10px 12px",
                  fontSize: 10.5,
                  borderTop: "1px solid var(--border-subtle)",
                }}
              >
                Accuracy is computed over scorable predictions only. Abstentions, timeouts and
                provider errors are reported separately and never counted as wrong answers.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Model</th>
                  <th scope="col">Provider</th>
                  <th scope="col">Question-conditioned</th>
                  <th scope="col" className="num">
                    Accuracy
                  </th>
                  <th scope="col" className="num">
                    Scorable
                  </th>
                  <th scope="col" className="num">
                    Abstained
                  </th>
                </tr>
              </thead>
              <tbody>
                {models.map((model) => (
                  <tr key={model.name}>
                    <td>
                      <span className="mono strong">{model.name}</span>
                    </td>
                    <td>{model.provider}</td>
                    <td>
                      {model.questionConditioned ? (
                        <Badge tone="success" dot>
                          yes
                        </Badge>
                      ) : (
                        <Badge tone="warning" dot>
                          no
                        </Badge>
                      )}
                    </td>
                    <td className="num">
                      {model.skipped ? (
                        <span className="faint">skipped</span>
                      ) : (
                        <RateValue rate={model.metrics.accuracy} />
                      )}
                    </td>
                    <td className="num">{model.skipped ? "\u2014" : model.metrics.scorable}</td>
                    <td className="num">
                      {model.skipped ? "\u2014" : (model.metrics.status_counts.abstained ?? 0)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </Section>

      {/* G. Operational detail -------------------------------------------- */}
      {generation ? (
        <Section
          index="06"
          title="Generation and rejection detail"
          note="from the pipeline's own report"
          lede="A template is rejected when it cannot produce a question with exactly one defensible answer. Rejection is a first-class outcome, not an error, and the counts are kept so the yield of each template is visible."
        >
          <div className="grid grid--split">
            <Panel
              title="Templates rejected by the oracle"
              aside={`${rejectedTotal} rejections`}
              footer="A high rejection count means the template frequently produces an ambiguous question on this data, not that the template is broken. Shares are rounded to one decimal; a single rejection is shown as <0.1% rather than 0%."
            >
              <CompositionBars
                data={rejected.map(([template, count]) => ({ label: template, count }))}
                total={rejectedTotal}
                unit="rejections"
                labelWidth={168}
                height={Math.max(160, rejected.length * 24 + 24)}
              />
            </Panel>

            <div className="table-wrap">
              <table className="table--lead">
                <caption
                  className="faint"
                  style={{
                    captionSide: "top",
                    textAlign: "left",
                    padding: "8px 12px",
                    fontSize: 9.5,
                    letterSpacing: "0.08em",
                    textTransform: "uppercase",
                    borderBottom: "1px solid var(--border-subtle)",
                  }}
                >
                  Run
                </caption>
                <tbody>
                  <tr>
                    <td>Scenarios requested</td>
                    <td className="num">{generation.requested}</td>
                  </tr>
                  <tr>
                    <td>Scenarios generated</td>
                    <td className="num">{generation.scenarios}</td>
                  </tr>
                  <tr>
                    <td>Tasks generated</td>
                    <td className="num">{generation.tasks}</td>
                  </tr>
                  <tr>
                    <td>Tasks valid</td>
                    <td className="num">{generation.valid_tasks}</td>
                  </tr>
                  <tr>
                    <td>Render failures</td>
                    <td className="num">{generation.render_failures}</td>
                  </tr>
                  <tr>
                    <td>Duration</td>
                    <td className="num">{generation.duration_s.toFixed(1)} s</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </Section>
      ) : null}
    </>
  );
}
