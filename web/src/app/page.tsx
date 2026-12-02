import Link from "next/link";
import { dataset, familyLabel, formatMs, formatPercent } from "@/data";
import { Badge, Metric, Metrics, Panel, RateValue, Section } from "@/components/ui";
import {
  AccuracyDotPlot,
  CompositionBars,
  ModelComparison,
  StatusStack,
} from "@/components/charts/Charts";
import { PipelineDiagram, TwoViewsDiagram } from "@/components/diagrams/Diagrams";

export default function OverviewPage() {
  const { summary, models, validation, mutations, generation } = dataset;
  const evaluated = models.filter((model) => !model.skipped);
  const primary = evaluated[0];
  const accuracy = primary?.metrics.accuracy;

  const familyData = Object.entries(summary.families).map(([family, count]) => ({
    label: familyLabel(family),
    count,
  }));

  const capabilityData = primary
    ? Object.entries(primary.metrics.by_family).map(([family, rate]) => ({
        label: familyLabel(family),
        rate,
      }))
    : [];

  return (
    <>
      <header className="page-head">
        <div className="page-head__text">
          <p className="eyebrow">Innodata AI Hackathon &middot; Visual Task Factory</p>
          <h1>Can AI actually see what operators see?</h1>
          <p className="page-head__lede">
            OpsSight measures whether multimodal models can correctly interpret industrial
            dashboards through reproducible visual-reasoning tasks with independently verified
            answers.
          </p>
        </div>
        <div className="row">
          <Link className="button button--primary" href="/tasks/">
            Explore tasks
          </Link>
          <Link className="button" href="/evaluation/">
            Explore evaluation
          </Link>
          <Link className="button" href="/validation/">
            Understand validation
          </Link>
        </div>
      </header>

      <Metrics>
        <Metric
          label="Scenarios"
          value={summary.scenarioCount}
          note="seeded and reproducible"
        />
        <Metric
          label="Tasks generated"
          value={summary.taskCount}
          note="four-option multiple choice"
        />
        <Metric
          label="Tasks validated"
          value={validation ? `${validation.valid}/${validation.tasks}` : "n/a"}
          note={validation ? `${validation.invalid} rejected` : undefined}
        />
        <Metric
          label="Mutations detected"
          value={mutations ? `${mutations.detected}/${mutations.total}` : "n/a"}
          note={mutations ? `${formatPercent(mutations.coverage, 0)} coverage` : undefined}
        />
        <Metric
          label="Models evaluated"
          value={evaluated.length}
          note={evaluated.map((model) => model.name).join(", ") || "none"}
        />
        <Metric
          label="Median inference"
          value={formatMs(primary?.metrics.latency.median_ms)}
          note={primary ? `${primary.name}, n=${primary.metrics.latency.n}` : undefined}
        />
      </Metrics>

      <Section
        title="Dataset composition"
        note={`${summary.taskCount} tasks across ${Object.keys(summary.families).length} reasoning families`}
      >
        <div className="grid grid--2">
          <Panel
            title="Tasks by reasoning family"
            aside={`total ${summary.taskCount}`}
            footer="Each family tests a different capability. A model that reads labels well may still fail to join two panels."
          >
            <CompositionBars data={familyData} total={summary.taskCount} />
          </Panel>

          <Panel title="Dataset dimensions">
            <dl className="kv">
              <dt>Scenarios</dt>
              <dd className="num">{summary.scenarioCount}</dd>
              <dt>Tasks</dt>
              <dd className="num">{summary.taskCount}</dd>
              <dt>Cross-panel</dt>
              <dd className="num">
                {summary.crossPanel}{" "}
                <span className="faint">
                  ({formatPercent(summary.crossPanel / summary.taskCount, 0)})
                </span>
              </dd>
              <dt>Single-panel</dt>
              <dd className="num">
                {summary.singlePanel}{" "}
                <span className="faint">
                  ({formatPercent(summary.singlePanel / summary.taskCount, 0)})
                </span>
              </dd>
              <dt>Layouts</dt>
              <dd>
                {Object.keys(summary.layouts).length}{" "}
                <span className="faint">{Object.keys(summary.layouts).join(", ")}</span>
              </dd>
              <dt>Themes</dt>
              <dd>
                {Object.keys(summary.themes).length}{" "}
                <span className="faint">{Object.keys(summary.themes).join(", ")}</span>
              </dd>
              <dt>Resolutions</dt>
              <dd>
                {Object.keys(summary.resolutions).length}{" "}
                <span className="faint">{Object.keys(summary.resolutions).join(", ")}</span>
              </dd>
              <dt>Difficulty</dt>
              <dd>
                {Object.entries(summary.difficulties)
                  .map(([level, count]) => `${level} ${count}`)
                  .join(" \u00b7 ")}
              </dd>
            </dl>
          </Panel>
        </div>
      </Section>

      <Section title="How a task is made" note="five stages, each a data contract">
        <Panel>
          <PipelineDiagram />
        </Panel>
      </Section>

      <Section title="The two views" note="why the answers can be trusted">
        <div className="grid grid--2">
          <Panel title="Scenario and ScenarioView">
            <TwoViewsDiagram />
          </Panel>
          <Panel title="Why it matters">
            <p className="muted" style={{ fontSize: 12.5, lineHeight: 1.65 }}>
              Reading chart values from the generator&rsquo;s own series would be a copy, not a
              check, and would pass even when the chart is drawn wrong. The validator instead
              inverts the y-axis mapping published on the rendered SVG, so a chart that is
              plotted incorrectly produces a different answer and the task is rejected.
            </p>
            <p className="muted" style={{ fontSize: 12.5, lineHeight: 1.65, marginTop: 12 }}>
              The same applies to text and to the schematic: every fact the oracle uses is read
              back from the painted page, not from the scenario that produced it.
            </p>
          </Panel>
        </div>
      </Section>

      <Section
        title="Model performance"
        note="accuracy over scorable predictions only"
      >
        <div className="grid grid--2">
          <Panel
            title="Accuracy with 95% intervals"
            aside="Wilson score"
            footer="The interval is the point. Mirage-OCR has six scorable predictions, so its interval spans most of the range."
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
            aside="all tasks"
            footer="An abstention, a timeout or a provider error is its own bucket. None of them is counted as a wrong answer."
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

        <div style={{ marginTop: "var(--space-4)" }}>
          <Panel
            title="Accuracy by capability"
            aside={primary?.name}
            footer="A capability with no scorable predictions is omitted rather than plotted at zero."
          >
            <AccuracyDotPlot data={capabilityData} />
          </Panel>
        </div>
      </Section>

      <Section title="Models evaluated" note={<Link href="/evaluation/">Full breakdown</Link>}>
        <div className="table-wrap">
          <table>
            <caption
              className="faint"
              style={{ captionSide: "bottom", textAlign: "left", padding: "10px 12px" }}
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
                    {model.skipped ? "\u2014" : (model.metrics.status_counts.unparseable ?? 0)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      {generation ? (
        <Section title="Generation run" note="from the pipeline's own report">
          <div className="grid grid--2">
            <Panel title="Pipeline">
              <dl className="kv">
                <dt>Scenarios requested</dt>
                <dd className="num">{generation.requested}</dd>
                <dt>Scenarios generated</dt>
                <dd className="num">{generation.scenarios}</dd>
                <dt>Tasks generated</dt>
                <dd className="num">{generation.tasks}</dd>
                <dt>Tasks valid</dt>
                <dd className="num">{generation.valid_tasks}</dd>
                <dt>Render failures</dt>
                <dd className="num">{generation.render_failures}</dd>
                <dt>Duration</dt>
                <dd className="num">{generation.duration_s.toFixed(1)} s</dd>
              </dl>
            </Panel>
            <Panel
              title="Templates rejected by the oracle"
              footer="A template is rejected when it cannot produce a question with exactly one defensible answer. Rejection is a first-class outcome, not an error."
            >
              <CompositionBars
                data={Object.entries(generation.rejected_templates).map(([template, count]) => ({
                  label: template,
                  count,
                }))}
                total={Object.values(generation.rejected_templates).reduce((a, b) => a + b, 0)}
                height={Math.max(140, Object.keys(generation.rejected_templates).length * 30 + 30)}
              />
            </Panel>
          </div>
        </Section>
      ) : null}
    </>
  );
}
