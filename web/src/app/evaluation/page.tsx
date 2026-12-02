import type { Metadata } from "next";
import { dataset, familyLabel, formatMs, formatPercent } from "@/data";
import { Badge, Metric, Metrics, PageHead, Panel, RateValue, Section } from "@/components/ui";
import {
  AccuracyDotPlot,
  AccuracyVsSample,
  LatencyScatter,
  ModelComparison,
  StatusStack,
} from "@/components/charts/Charts";

export const metadata: Metadata = {
  title: "Evaluation",
  description:
    "Model accuracy by capability, difficulty, layout and resolution, with sample sizes and Wilson intervals.",
};

const STATUS_ORDER = [
  "correct",
  "incorrect",
  "unparseable",
  "timeout",
  "provider_error",
  "unsupported",
  "skipped",
];

export default function EvaluationPage() {
  const { models } = dataset;
  const evaluated = models.filter((model) => !model.skipped);

  return (
    <>
      <PageHead
        eyebrow="Results"
        title="Evaluation"
        lede="Accuracy is computed over scorable predictions only. An abstention, a timeout or a provider error is reported in its own bucket and never counted as a wrong answer. Every figure carries its sample size and a Wilson score interval."
      />

      {evaluated.length === 0 ? (
        <div className="empty">
          <span className="empty__title">No model was evaluated in this run</span>
          <span>
            Configure credentials and run <code>opssight evaluate</code>.
          </span>
        </div>
      ) : null}

      {evaluated.length > 0 ? (
        <>
          <Section title="Model comparison" note="accuracy with 95% intervals">
            <div className="grid grid--2">
              <Panel
                title="Accuracy"
                aside="Wilson score"
                footer="The intervals overlap substantially. With these sample sizes the data does not support a ranking."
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

            <div className="grid grid--2" style={{ marginTop: "var(--space-4)" }}>
              <Panel title="Latency" aside="median vs p95">
                <LatencyScatter
                  models={evaluated.map((model) => ({
                    name: model.name,
                    median: model.metrics.latency.median_ms,
                    p95: model.metrics.latency.p95_ms,
                    n: model.metrics.latency.n,
                  }))}
                />
              </Panel>
              <Panel
                title="Accuracy against sample size"
                footer="A cell with a small n can look extreme by chance. The bubble size is n."
              >
                <AccuracyVsSample
                  data={Object.entries({
                    ...evaluated[0].metrics.by_family,
                    ...evaluated[0].metrics.by_difficulty,
                    ...evaluated[0].metrics.by_layout,
                    ...evaluated[0].metrics.by_resolution,
                  }).map(([label, rate]) => ({ label, rate }))}
                />
              </Panel>
            </div>
          </Section>

          {evaluated.map((model) => {
            const metrics = model.metrics;
            const capabilityData = Object.entries(metrics.by_family).map(([family, rate]) => ({
              label: familyLabel(family),
              rate,
            }));

            return (
              <Section
                key={model.name}
                title={model.name}
                note={<Badge tone="neutral">{model.provider}</Badge>}
              >
                <p
                  className="muted"
                  style={{ marginBottom: "var(--space-4)", fontSize: 12.5, maxWidth: "78ch" }}
                >
                  {model.notes}
                </p>

                <Metrics>
                  <Metric
                    label="Accuracy"
                    value={formatPercent(metrics.accuracy.value)}
                    note={
                      metrics.accuracy.ci_low != null
                        ? `95% CI ${Math.round(metrics.accuracy.ci_low * 100)}\u2013${Math.round(
                            (metrics.accuracy.ci_high ?? 0) * 100,
                          )}%`
                        : undefined
                    }
                  />
                  <Metric
                    label="Scorable"
                    value={metrics.accuracy.n}
                    note={`of ${metrics.total_tasks} tasks`}
                  />
                  <Metric
                    label="Abstained"
                    value={metrics.status_counts.unparseable ?? 0}
                    note="recorded as unparseable"
                  />
                  <Metric
                    label="Median latency"
                    value={formatMs(metrics.latency.median_ms)}
                    note={`n=${metrics.latency.n}`}
                  />
                  <Metric
                    label="Question-conditioned"
                    value={model.questionConditioned ? "yes" : "no"}
                    note={
                      model.questionConditioned ? "receives the question" : "scores options only"
                    }
                  />
                </Metrics>

                <div className="grid grid--2" style={{ marginTop: "var(--space-4)" }}>
                  <Panel
                    title="Accuracy by capability"
                    footer="A capability with no scorable predictions is omitted rather than plotted at zero."
                  >
                    <AccuracyDotPlot data={capabilityData} />
                  </Panel>
                  <Panel title="Accuracy by difficulty">
                    <AccuracyDotPlot
                      data={Object.entries(metrics.by_difficulty).map(([label, rate]) => ({
                        label,
                        rate,
                      }))}
                    />
                  </Panel>
                </div>

                <div className="grid grid--2" style={{ marginTop: "var(--space-4)" }}>
                  <Panel title="Accuracy by layout">
                    <AccuracyDotPlot
                      data={Object.entries(metrics.by_layout).map(([label, rate]) => ({
                        label,
                        rate,
                      }))}
                    />
                  </Panel>
                  <Panel title="Accuracy by resolution">
                    <AccuracyDotPlot
                      data={Object.entries(metrics.by_resolution).map(([label, rate]) => ({
                        label,
                        rate,
                      }))}
                    />
                  </Panel>
                </div>

                <div className="grid grid--2" style={{ marginTop: "var(--space-4)" }}>
                  <Panel title="Cross-panel vs single-panel">
                    <AccuracyDotPlot
                      data={Object.entries(metrics.by_cross_panel).map(([label, rate]) => ({
                        label: label.replace("_", " "),
                        rate,
                      }))}
                    />
                  </Panel>
                  <Panel title="Prediction status" flush>
                    <div className="table-wrap table-wrap--flush">
                      <table>
                        <thead>
                          <tr>
                            <th scope="col">Status</th>
                            <th scope="col" className="num">
                              Count
                            </th>
                            <th scope="col" className="num">
                              Share
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {STATUS_ORDER.filter((status) => metrics.status_counts[status]).map(
                            (status) => (
                              <tr key={status}>
                                <td>
                                  <span className="mono">{status}</span>
                                </td>
                                <td className="num">{metrics.status_counts[status]}</td>
                                <td className="num faint">
                                  {formatPercent(
                                    metrics.status_counts[status] / metrics.total_tasks,
                                    0,
                                  )}
                                </td>
                              </tr>
                            ),
                          )}
                        </tbody>
                      </table>
                    </div>
                  </Panel>
                </div>

                <div style={{ marginTop: "var(--space-4)" }}>
                  <Panel title="Full breakdown with intervals" flush>
                    <div className="table-wrap table-wrap--flush">
                      <table>
                        <thead>
                          <tr>
                            <th scope="col">Group</th>
                            <th scope="col">Value</th>
                            <th scope="col" className="num">
                              Accuracy
                            </th>
                            <th scope="col" className="num">
                              n
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {(
                            [
                              ["Family", metrics.by_family],
                              ["Difficulty", metrics.by_difficulty],
                              ["Layout", metrics.by_layout],
                              ["Resolution", metrics.by_resolution],
                              ["Complexity", metrics.by_complexity],
                              ["Panels", metrics.by_cross_panel],
                            ] as const
                          ).flatMap(([group, rates]) =>
                            Object.entries(rates).map(([value, rate]) => (
                              <tr key={`${group}-${value}`}>
                                <td className="faint">{group}</td>
                                <td>
                                  <span className="mono">{value}</span>
                                </td>
                                <td className="num">
                                  <RateValue rate={rate} />
                                </td>
                                <td className="num">{rate.n}</td>
                              </tr>
                            )),
                          )}
                        </tbody>
                      </table>
                    </div>
                  </Panel>
                </div>
              </Section>
            );
          })}

          <Section title="Methodological limitations">
            <div className="grid grid--2">
              <Panel title="What these numbers do not show">
                <ul className="trace">
                  <li>
                    They are not a ranking. The intervals overlap, and the sample sizes differ by
                    an order of magnitude.
                  </li>
                  <li>
                    Mirage&rsquo;s documented interface takes no question, so its decision form
                    measures option discrimination rather than question-conditioned reasoning.
                  </li>
                  <li>
                    Benchmark performance is not general real-world capability. The dashboards are
                    synthetic.
                  </li>
                </ul>
              </Panel>
              <Panel title="How to read the intervals">
                <p className="muted" style={{ fontSize: 12.5, lineHeight: 1.65 }}>
                  A 95% Wilson interval describes the range of accuracies compatible with the
                  observed result at this sample size. Mirage-OCR has six scorable predictions, so
                  its interval spans most of the range and its point estimate carries very little
                  information on its own.
                </p>
              </Panel>
            </div>
          </Section>
        </>
      ) : null}
    </>
  );
}
