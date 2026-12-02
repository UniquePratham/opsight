import Link from "next/link";
import { dataset, familyLabel, formatMs } from "@/data";
import { Badge, Panel, RateCell, Section, Stat, StatStrip } from "@/components/ui";
import { AccuracyBars, CapabilityRadar, StatusStack } from "@/components/charts/Charts";
import { PipelineDiagram, TwoViewsDiagram } from "@/components/diagrams/Diagrams";
import { Reveal } from "@/components/motion/Reveal";
import { CountUp } from "@/components/motion/CountUp";

export default function OverviewPage() {
  const { summary, models, validation, mutations, generation } = dataset;
  const evaluated = models.filter((model) => !model.skipped);
  const primary = evaluated[0];
  const accuracy = primary?.metrics.accuracy;

  const familyRows = Object.entries(summary.families).map(([family, count]) => ({
    label: familyLabel(family),
    count,
  }));

  const capabilityRows = primary
    ? Object.entries(primary.metrics.by_family).map(([family, rate]) => ({
        label: familyLabel(family),
        rate,
      }))
    : [];

  return (
    <>
      <section className="hero">
        <div>
          <p className="eyebrow">Innodata AI Hackathon &middot; Visual Task Factory</p>
          <h1 className="hero__title">
            A benchmark that tests whether a model can actually read an industrial dashboard.
          </h1>
          <p className="lede">
            OpsSight generates synthetic monitoring interfaces, derives visual-reasoning
            questions from the same structured scenario that produced them, and computes every
            reference answer in deterministic Python. The answer is then re-derived from the
            rendered screenshot, so a task whose evidence is not visible is rejected rather
            than shipped.
          </p>
          <div className="hero__actions">
            <Link className="button button--primary" href="/tasks/">
              Browse {summary.taskCount} tasks
            </Link>
            <Link className="button" href="/evaluation/">
              See the evaluation
            </Link>
            <Link className="button" href="/validation/">
              How validation works
            </Link>
          </div>
        </div>

        <aside className="hero__panel" aria-label="Headline result">
          <p className="eyebrow">Local baseline</p>
          <p className="hero__figure">
            {accuracy?.value != null ? (
              <CountUp value={accuracy.value * 100} decimals={1} suffix="%" />
            ) : (
              "n/a"
            )}
          </p>
          <p className="hero__figure-note">
            {primary?.name ?? "no model"} accuracy on {accuracy?.n ?? 0} scorable tasks
            {accuracy?.ci_low != null && accuracy?.ci_high != null ? (
              <>
                {" "}
                &middot; 95% CI {Math.round(accuracy.ci_low * 100)}&ndash;
                {Math.round(accuracy.ci_high * 100)}%
              </>
            ) : null}
          </p>
          <ul className="hero__list">
            <li>
              <span>Tasks generated</span>
              <span>{summary.taskCount}</span>
            </li>
            <li>
              <span>Tasks passing validation</span>
              <span>{validation ? `${validation.valid} / ${validation.tasks}` : "n/a"}</span>
            </li>
            <li>
              <span>Mutations detected</span>
              <span>{mutations ? `${mutations.detected} / ${mutations.total}` : "n/a"}</span>
            </li>
            <li>
              <span>Median inference</span>
              <span>{formatMs(primary?.metrics.latency.median_ms)}</span>
            </li>
          </ul>
        </aside>
      </section>

      <Section title="What the dataset contains">
        <StatStrip>
          <Stat label="Scenarios" value={String(summary.scenarioCount)} note="seeded, reproducible" />
          <Stat label="Tasks" value={String(summary.taskCount)} note="four-option multiple choice" />
          <Stat
            label="Cross-panel"
            value={String(summary.crossPanel)}
            note={`${summary.singlePanel} single-panel`}
          />
          <Stat
            label="Layouts"
            value={String(Object.keys(summary.layouts).length)}
            note="materially different"
          />
          <Stat
            label="Themes"
            value={String(Object.keys(summary.themes).length)}
            note="dark, light, contrast, compact"
          />
          <Stat
            label="Resolutions"
            value={String(Object.keys(summary.resolutions).length)}
            note="720p to 1600x900"
          />
        </StatStrip>
      </Section>

      <Section title="How a task is made">
        <Reveal>
          <PipelineDiagram />
        </Reveal>
      </Section>

      <Section title="Reasoning families">
        <div className="grid-2">
          <Panel title="Tasks per family" className="panel--chart">
            <div className="bars">
              {familyRows.map((row) => (
                <div className="bar-row" key={row.label}>
                  <span className="bar-row__label" title={row.label}>
                    {row.label}
                  </span>
                  <span className="bar-row__track">
                    <span
                      className="bar-row__fill"
                      style={{ width: `${(row.count / summary.taskCount) * 100}%` }}
                    />
                  </span>
                  <span className="bar-row__value">{row.count}</span>
                </div>
              ))}
            </div>
          </Panel>

          <Panel
            title="Capability profile"
            aside={<span className="dim">{primary?.name}</span>}
            className="panel--chart"
          >
            {primary ? (
              <CapabilityRadar data={capabilityRows} />
            ) : (
              <p className="dim">No model was evaluated.</p>
            )}
          </Panel>
        </div>
      </Section>

      <Section title="Accuracy by capability" aside={<span className="dim">with 95% intervals</span>}>
        <Panel title={primary?.name ?? "No model"}>
          {primary ? (
            <AccuracyBars data={capabilityRows} />
          ) : (
            <p className="dim">No model was evaluated.</p>
          )}
        </Panel>
      </Section>

      <Section title="Models evaluated" aside={<Link href="/evaluation/">Full breakdown</Link>}>
        <div className="table-wrap">
          <table>
            <caption
              className="dim"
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
                    <span className="mono">{model.name}</span>
                  </td>
                  <td className="muted">{model.provider}</td>
                  <td>
                    {model.questionConditioned ? (
                      <Badge tone="ok">yes</Badge>
                    ) : (
                      <Badge tone="warn">no</Badge>
                    )}
                  </td>
                  <td className="num">
                    {model.skipped ? (
                      <span className="dim">skipped</span>
                    ) : (
                      <RateCell rate={model.metrics.accuracy} />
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

        {evaluated.length > 0 ? (
          <div style={{ marginTop: 16 }}>
            <Panel title="Prediction status" className="panel--chart">
              <StatusStack
                models={evaluated.map((model) => ({
                  name: model.name,
                  counts: model.metrics.status_counts,
                  total: model.metrics.total_tasks,
                }))}
              />
            </Panel>
          </div>
        ) : null}
      </Section>

      <Section title="The design decision">
        <div className="grid-2">
          <Panel title="Two views of one scenario">
            <TwoViewsDiagram />
          </Panel>
          <Panel title="Why it matters">
            <p className="muted" style={{ fontSize: 13, lineHeight: 1.6 }}>
              Reading chart values from the generator&rsquo;s own series would be a copy, not a
              check, and would pass even when the chart is drawn wrong. The validator instead
              inverts the y-axis mapping published on the rendered SVG, so a chart that is
              plotted incorrectly produces a different answer and the task is rejected.
            </p>
            <p className="muted" style={{ fontSize: 13, lineHeight: 1.6, marginTop: 12 }}>
              The same applies to text and to the schematic: every fact the oracle uses is read
              back from the painted page, not from the scenario that produced it.
            </p>
          </Panel>
        </div>
      </Section>

      {generation ? (
        <Section title="Generation run">
          <div className="grid-2">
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
            <Panel title="Templates rejected by the oracle">
              <p className="dim" style={{ marginBottom: 12, fontSize: 12 }}>
                A template is rejected when it cannot produce a question with exactly one
                defensible answer. Rejection is a first-class outcome, not an error.
              </p>
              <div className="bars">
                {Object.entries(generation.rejected_templates)
                  .sort((a, b) => b[1] - a[1])
                  .slice(0, 6)
                  .map(([template, count]) => (
                    <div className="bar-row" key={template}>
                      <span className="bar-row__label" title={template}>
                        {template}
                      </span>
                      <span className="bar-row__track">
                        <span
                          className="bar-row__fill"
                          style={{
                            width: `${
                              (count / Math.max(...Object.values(generation.rejected_templates))) * 100
                            }%`,
                          }}
                        />
                      </span>
                      <span className="bar-row__value">{count}</span>
                    </div>
                  ))}
              </div>
            </Panel>
          </div>
        </Section>
      ) : null}
    </>
  );
}
