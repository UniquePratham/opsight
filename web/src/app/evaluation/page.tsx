import type { Metadata } from "next";
import { dataset, familyLabel, formatMs, formatPercent } from "@/data";
import { Badge, Panel, RateCell, Section, Stat, StatStrip } from "@/components/ui";
import {
  AccuracyBars,
  AccuracyVsSample,
  CapabilityRadar,
  LatencyScatter,
  StatusStack,
} from "@/components/charts/Charts";
import { Reveal } from "@/components/motion/Reveal";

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
      <header style={{ marginBottom: 28 }}>
        <p className="eyebrow">Results</p>
        <h1 style={{ margin: "8px 0 12px" }}>Evaluation</h1>
        <p className="lede">
          Accuracy is computed over scorable predictions only. An abstention, a timeout or a
          provider error is reported in its own bucket and never counted as a wrong answer.
          Every figure carries its sample size and a Wilson score interval.
        </p>
      </header>

      {evaluated.length === 0 ? (
        <div className="empty">
          No model was evaluated in this run. Configure credentials and run{" "}
          <code>opssight evaluate</code>.
        </div>
      ) : null}

      {evaluated.length > 0 ? (
        <Section title="Model comparison">
          <div className="grid-2">
            <Panel title="Prediction status" className="panel--chart">
              <StatusStack
                models={evaluated.map((model) => ({
                  name: model.name,
                  counts: model.metrics.status_counts,
                  total: model.metrics.total_tasks,
                }))}
              />
            </Panel>
            <Panel title="Latency" className="panel--chart">
              <LatencyScatter
                models={evaluated.map((model) => ({
                  name: model.name,
                  median: model.metrics.latency.median_ms,
                  p95: model.metrics.latency.p95_ms,
                  n: model.metrics.latency.n,
                }))}
              />
            </Panel>
          </div>
        </Section>
      ) : null}

      {evaluated.map((model) => {
        const metrics = model.metrics;
        const capabilityRows = Object.entries(metrics.by_family).map(([family, rate]) => ({
          label: familyLabel(family),
          rate,
        }));
        const allGroups = Object.entries({
          ...metrics.by_family,
          ...metrics.by_difficulty,
          ...metrics.by_layout,
          ...metrics.by_resolution,
        }).map(([label, rate]) => ({ label, rate }));

        return (
          <Section
            key={model.name}
            title={model.name}
            aside={<Badge tone="neutral">{model.provider}</Badge>}
          >
            <p className="muted" style={{ marginBottom: 16, fontSize: 13, maxWidth: "72ch" }}>
              {model.notes}
            </p>

            <StatStrip>
              <Stat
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
              <Stat
                label="Scorable"
                value={String(metrics.accuracy.n)}
                note={`of ${metrics.total_tasks} tasks`}
              />
              <Stat
                label="Abstained"
                value={String(metrics.status_counts.unparseable ?? 0)}
                note="recorded as unparseable"
              />
              <Stat
                label="Median latency"
                value={formatMs(metrics.latency.median_ms)}
                note={`n=${metrics.latency.n}`}
              />
              <Stat
                label="Question-conditioned"
                value={model.questionConditioned ? "yes" : "no"}
                note={model.questionConditioned ? "receives the question" : "scores options only"}
              />
            </StatStrip>

            <div className="grid-2" style={{ marginTop: 16 }}>
              <Panel title="Capability profile" className="panel--chart">
                <CapabilityRadar data={capabilityRows} />
              </Panel>
              <Panel title="Accuracy by capability" className="panel--chart">
                <AccuracyBars data={capabilityRows} />
              </Panel>
            </div>

            <div className="grid-2" style={{ marginTop: 16 }}>
              <Panel title="Accuracy by difficulty" className="panel--chart">
                <AccuracyBars
                  data={Object.entries(metrics.by_difficulty).map(([label, rate]) => ({
                    label,
                    rate,
                  }))}
                />
              </Panel>
              <Panel title="Accuracy by layout" className="panel--chart">
                <AccuracyBars
                  data={Object.entries(metrics.by_layout).map(([label, rate]) => ({
                    label,
                    rate,
                  }))}
                />
              </Panel>
            </div>

            <div className="grid-2" style={{ marginTop: 16 }}>
              <Panel title="Accuracy by resolution" className="panel--chart">
                <AccuracyBars
                  data={Object.entries(metrics.by_resolution).map(([label, rate]) => ({
                    label,
                    rate,
                  }))}
                />
              </Panel>
              <Panel title="Accuracy against sample size" className="panel--chart">
                <p className="dim" style={{ fontSize: 12, marginBottom: 8 }}>
                  A cell with a small n can look extreme by chance. The bubble size is n.
                </p>
                <AccuracyVsSample data={allGroups} />
              </Panel>
            </div>

            <div className="grid-2" style={{ marginTop: 16 }}>
              <Panel title="Cross-panel vs single-panel" className="panel--chart">
                <AccuracyBars
                  data={Object.entries(metrics.by_cross_panel).map(([label, rate]) => ({
                    label: label.replace("_", " "),
                    rate,
                  }))}
                />
              </Panel>
              <Panel title="Prediction status" className="panel--chart">
                <div className="table-wrap" style={{ border: "none" }}>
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
                            <td className="mono">{status}</td>
                            <td className="num">{metrics.status_counts[status]}</td>
                            <td className="num dim">
                              {formatPercent(metrics.status_counts[status] / metrics.total_tasks, 0)}
                            </td>
                          </tr>
                        ),
                      )}
                    </tbody>
                  </table>
                </div>
              </Panel>
            </div>

            <div style={{ marginTop: 16 }}>
              <Panel title="Full breakdown with intervals">
                <div className="table-wrap" style={{ border: "none" }}>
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
                            <td className="dim">{group}</td>
                            <td className="mono">{value}</td>
                            <td className="num">
                              <RateCell rate={rate} />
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

      <Section title="Charts from the report">
        <div className="grid-2">
          {[
            "comparison",
            "status",
            "latency",
            "mirage-family",
            "mirage-difficulty",
            "mirage-failures",
          ].map((name) => (
            <Reveal key={name}>
              <figure style={{ margin: 0 }}>
                <img
                  src={`/charts/${name}.png`}
                  alt={`Report chart: ${name.replace("-", " ")}`}
                  width={700}
                  height={320}
                  loading="lazy"
                  decoding="async"
                  style={{
                    width: "100%",
                    height: "auto",
                    border: "1px solid var(--line)",
                    borderRadius: "var(--radius)",
                  }}
                />
                <figcaption className="dim" style={{ fontSize: 11, marginTop: 6 }}>
                  {name.replace(/-/g, " ")}
                </figcaption>
              </figure>
            </Reveal>
          ))}
        </div>
      </Section>
    </>
  );
}
