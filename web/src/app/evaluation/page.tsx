import type { Metadata } from "next";
import { dataset, familyLabel, formatMs, formatPercent } from "@/data";
import { Badge, PageHead, Panel, Section, Stat, Strip } from "@/components/ui";
import {
  IntervalDotPlot,
  LatencyBars,
  ModelComparison,
  StatusStack,
  CompositionBars,
} from "@/components/charts/Charts";

export const metadata: Metadata = {
  title: "Evaluation",
  description:
    "Model accuracy by capability, difficulty, layout and resolution, with sample sizes and Wilson intervals.",
};

const STATUS_ORDER = [
  "correct",
  "incorrect",
  "abstained",
  "unparseable",
  "timeout",
  "provider_error",
  "unsupported",
  "skipped",
];

export default function EvaluationPage() {
  const { models, research } = dataset;
  const evaluated = models.filter((model) => !model.skipped);
  const sectionIndex = (offset: number) => String(evaluated.length + offset + 1).padStart(2, "0");
  const comparisonSections = research?.comparisons.length ? 1 : 0;
  const frontierSections = dataset.frontierRuns.length > 0 ? 1 : 0;

  return (
    <>
      <PageHead
        eyebrow="Results"
        title="Evaluation"
        lede="Accuracy is computed over scorable predictions only. An abstention, a timeout or a provider error is reported in its own bucket and never counted as a wrong answer. Every figure carries its sample size and a Wilson score interval."
      />
      <p className="chart__caption">Active run <code>{dataset.activeRunId}</code> · {dataset.benchmark.benchmark_version} · {dataset.summary.taskCount} generated tasks, {dataset.research?.validation.scoring_population ?? dataset.summary.taskCount} accepted after audit.</p>
      {dataset.frontierRuns.length > 0 ? (
        <Section
          index="01"
          title="Question-conditioned vision model"
          note="real run, image + question + options"
          lede="A local vision model received the dashboard image, the question and the four options. It is the only question-conditioned experiment here, so it is the only one that measures visual reasoning rather than option discrimination. Both runs are reported with their own population and disclosure."
        >
          <div className="table-wrap">
            <table className="table--lead">
              <thead>
                <tr>
                  <th scope="col">Run</th>
                  <th scope="col">Model</th>
                  <th scope="col" className="num">Correct / scorable</th>
                  <th scope="col" className="num">Accuracy</th>
                  <th scope="col" className="num">Coverage</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {dataset.frontierRuns.map((run) => (
                  <tr key={run.label}>
                    <td>
                      <span className="strong">{run.label}</span>
                      <div className="faint" style={{ fontSize: 10.5, marginTop: 2 }}>{run.disclosure}</div>
                    </td>
                    <td>
                      <span className="mono">{run.model_id ?? run.model}</span>
                      <div className="faint" style={{ fontSize: 10.5, marginTop: 2 }}>{run.input_mode}</div>
                    </td>
                    <td className="num">{run.correct} / {run.scorable}</td>
                    <td className="num">
                      {formatPercent(run.accuracy.value, 1)}
                      <div className="faint" style={{ fontSize: 10.5 }}>
                        {run.accuracy.ci_low != null ? `CI ${Math.round(run.accuracy.ci_low * 100)}\u2013${Math.round((run.accuracy.ci_high ?? 0) * 100)}%` : ""}
                      </div>
                    </td>
                    <td className="num">{formatPercent(run.coverage.value, 1)}</td>
                    <td className="faint" style={{ fontSize: 10.5 }}>
                      {Object.entries(run.status_counts).map(([status, count]) => `${count} ${status}`).join(" \u00b7 ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="chart__caption">
            The fresh held-out set was generated after the previous release: 72 tasks, 12 per family, zero shared
            images or scenario identifiers with the published dataset. Accuracy is 12/69 (17.4%, 95% CI
            10.2–28.0%) and coverage is 69/72 (95.8%). The interval includes the 25% random-choice reference, so
            the result does not establish below-chance performance; it establishes that this model shows no
            reliable reading ability on these dashboards. The published-split run is labelled because its
            references were public before it ran, and it is not an unseen test set.
          </p>
        </Section>
      ) : null}
      {dataset.frontier ? <p className="prose">Earlier frontier attempt: <strong>not run</strong>. {dataset.frontier.requested_tasks} test tasks selected; {dataset.frontier.raw_predictions} raw predictions. Provider credentials and model identifiers were absent.</p> : null}

      {evaluated.length === 0 ? (
        <div className="empty" style={{ marginTop: "var(--space-8)" }}>
          <span className="empty__title">No model was evaluated in this run</span>
          <span>
            Configure credentials and run <code>opssight evaluate</code>.
          </span>
        </div>
      ) : null}

      {evaluated.length > 0 ? (
        <>
          <Section
            index="02"
            title="Separate baseline experiments"
            note="accuracy with 95% intervals"
            lede="Decision-form option discrimination and OCR matching use incompatible input modes. The summaries below are separate experiments, not a ranking or paired reasoning comparison."
          >
            <div className="grid grid--split">
              <Panel
                title="Accuracy"
                aside="Wilson score"
                footer="A point estimate without its sample count, coverage and interval does not support a model ranking."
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

            <div style={{ marginTop: "var(--space-6)" }}>
              <Panel title="Latency" aside="milliseconds per prediction">
                <LatencyBars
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

          {evaluated.map((model, modelIndex) => {
            const metrics = model.metrics;
            // Build from the dataset's own family list, not from the model's
            // results: a family the model never produced a scorable prediction
            // for is absent from `by_family`, and silently dropping it would
            // hide the gap. It is reported as unavailable instead.
            const capabilityData = Object.keys(dataset.summary.families).map((family) => ({
              label: familyLabel(family),
              rate:
                metrics.by_family[family] ??
                ({ value: null, successes: 0, n: 0, ci_low: null, ci_high: null } as const),
            }));

            return (
              <Section
                key={model.name}
                index={`0${modelIndex + 3}`}
                title={model.name}
                note={<Badge tone="neutral">{model.provider}</Badge>}
                lede={model.notes}
              >
                <Strip>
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
                    value={metrics.accuracy.n}
                    note={`of ${metrics.total_tasks} tasks`}
                  />
                  <Stat
                    label="Abstained"
                    value={metrics.status_counts.abstained ?? 0}
                    note="explicit refusal or ambiguous OCR match"
                  />
                  <Stat
                    label="Median latency"
                    value={formatMs(metrics.latency.median_ms)}
                    note={`n=${metrics.latency.n}`}
                  />
                  <Stat
                    label="Question-conditioned"
                    value={model.questionConditioned ? "yes" : "no"}
                    note={
                      metrics.input_mode ?? "input mode unavailable"
                    }
                    small
                  />
                </Strip>

                <div style={{ marginTop: "var(--space-6)" }}>
                  <Panel
                    title="Accuracy by axis"
                    aside="95% Wilson intervals"
                    footer="Each axis is a separate question. A group with no scorable prediction is listed as unavailable rather than plotted at zero."
                  >
                    <div className="grid grid--2">
                      <div>
                        <h4 className="axis-label">Reasoning family</h4>
                        <IntervalDotPlot
                          data={capabilityData}
                          label="Accuracy by capability, with 95% confidence intervals"
                          showUnavailable
                        />
                      </div>
                      <div>
                        <h4 className="axis-label">Difficulty</h4>
                        <IntervalDotPlot
                          data={Object.entries(metrics.by_difficulty).map(([label, rate]) => ({
                            label,
                            rate,
                          }))}
                          label="Accuracy by difficulty, with 95% confidence intervals"
                          showUnavailable
                        />
                      </div>
                      <div>
                        <h4 className="axis-label">Layout</h4>
                        <IntervalDotPlot
                          data={Object.entries(metrics.by_layout).map(([label, rate]) => ({
                            label,
                            rate,
                          }))}
                          label="Accuracy by layout, with 95% confidence intervals"
                          showUnavailable
                        />
                      </div>
                      <div>
                        <h4 className="axis-label">Resolution</h4>
                        <IntervalDotPlot
                          data={Object.entries(metrics.by_resolution).map(([label, rate]) => ({
                            label,
                            rate,
                          }))}
                          label="Accuracy by resolution, with 95% confidence intervals"
                          showUnavailable
                        />
                      </div>
                      <div>
                        <h4 className="axis-label">Panel count</h4>
                        <IntervalDotPlot
                          data={Object.entries(metrics.by_cross_panel).map(([label, rate]) => ({
                            label: label.replace("_", " "),
                            rate,
                          }))}
                          label="Accuracy by panel count, with 95% confidence intervals"
                          showUnavailable
                        />
                      </div>
                      <div>
                        <h4 className="axis-label">Prediction status</h4>
                        <div className="table-wrap">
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
                                        1,
                                      )}
                                    </td>
                                  </tr>
                                ),
                              )}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    </div>
                  </Panel>
                </div>

                <div style={{ marginTop: "var(--space-4)" }}>
                  <Panel
                    title="Full breakdown with intervals"
                    aside="grouped by axis"
                    flush
                  >
                    <div className="table-wrap table-wrap--flush">
                      <table>
                        <thead>
                          <tr>
                            <th scope="col">Axis</th>
                            <th scope="col">Value</th>
                            <th scope="col" className="num">
                              Accuracy
                            </th>
                            <th scope="col" className="num">
                              95% CI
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
                                  {rate.n === 0 ? (
                                    <span className="faint">unavailable</span>
                                  ) : (
                                    <span className="strong">{formatPercent(rate.value)}</span>
                                  )}
                                </td>
                                <td className="num faint">
                                  {rate.ci_low === null || rate.ci_high === null
                                    ? "\u2014"
                                    : `${Math.round(rate.ci_low * 100)}\u2013${Math.round(
                                        rate.ci_high * 100,
                                      )}%`}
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

          <Section index={sectionIndex(2)} title="Methodological limitations">
            <div className="grid grid--split">
              <div>
                <h3 style={{ marginBottom: "var(--space-3)" }}>What these numbers do not show</h3>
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
              </div>
              <div>
                <h3 style={{ marginBottom: "var(--space-3)" }}>How to read the intervals</h3>
                <p className="prose">
                  A 95% Wilson interval describes the range of accuracies compatible with the
                  observed result at this sample size. The accuracy denominator counts scorable
                  outputs; coverage and exact-match denominators include all requested tasks.
                </p>
              </div>
            </div>
          </Section>

          {research ? (
            <>
              <Section
                index={sectionIndex(3)}
                title="Coverage and error taxonomy"
                note="what the model received, and how it fails"
                lede="Accuracy alone lets a model that answers six tasks look competitive with one that answers all of them. Coverage is the share of attempts that produced a scorable answer, and the error taxonomy says what kind of mistake each wrong answer was."
              >
                {research.baselines ? (
                  <Strip>
                    <Stat
                      label="Random choice"
                      value={formatPercent(research.baselines.random_choice.accuracy.value, 1)}
                      note={research.baselines.random_choice.description}
                    />
                    <Stat
                      label="Most-common option"
                      value={formatPercent(research.baselines.most_common_option.accuracy.value, 1)}
                      note={research.baselines.most_common_option.description}
                    />
                    <Stat
                      label="Position balance"
                      value={research.baselines.position_distribution.uniform ? "uniform" : "skewed"}
                      note={`\u03c7\u00b2 ${research.baselines.position_distribution.chi2}, ${research.baselines.position_distribution.degrees_of_freedom} df`}
                    />
                    <Stat
                      label="Answer positions"
                      value={Object.entries(research.baselines.position_distribution.counts)
                        .map(([key, count]) => `${key}${count}`)
                        .join(" ")}
                      note="correct answer per option slot"
                      small
                    />
                  </Strip>
                ) : null}

                <div className="table-wrap" style={{ marginTop: "var(--space-5)" }}>
                  <table className="table--lead">
                    <thead>
                      <tr>
                        <th scope="col">Model</th>
                        <th scope="col">Input mode</th>
                        <th scope="col" className="num">
                          Coverage
                        </th>
                        <th scope="col" className="num">
                          Accuracy
                        </th>
                        <th scope="col" className="num">
                          Exact match
                        </th>
                        <th scope="col" className="num">
                          Abstained
                        </th>
                        <th scope="col" className="num">
                          Invalid
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {research.models.map((entry) => (
                        <tr key={entry.model}>
                          <td>
                            <span className="mono strong">{entry.model}</span>
                          </td>
                          <td>
                            <span className="mono" style={{ fontSize: 10.5 }}>
                              {entry.metrics.input_mode ?? "\u2014"}
                            </span>
                          </td>
                          <td className="num">
                            {formatPercent(entry.metrics.coverage?.value ?? null, 1)}
                            <span className="faint">
                              {" "}
                              ({entry.metrics.scorable}/{entry.metrics.total_tasks})
                            </span>
                          </td>
                          <td className="num">{formatPercent(entry.metrics.accuracy?.value ?? null, 1)}</td>
                          <td className="num faint">
                            {formatPercent(entry.metrics.exact_match_rate?.value ?? null, 1)}
                          </td>
                          <td className="num faint">
                            {formatPercent(entry.metrics.abstention_rate?.value ?? null, 1)}
                          </td>
                          <td className="num faint">
                            {formatPercent(entry.metrics.invalid_output_rate?.value ?? null, 1)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="grid grid--2" style={{ marginTop: "var(--space-5)" }}>
                  {research.models.map((entry) => {
                    const errors = Object.entries(entry.errors);
                    if (errors.length === 0) return null;
                    return (
                      <Panel
                        key={entry.model}
                        title={`${entry.model} \u00b7 error taxonomy`}
                        aside={`${errors.reduce((sum, [, count]) => sum + count, 0)} failures`}
                        footer="A near-miss numeric answer is classified as distractor confusion rather than a reasoning failure, because that is a discrimination error. A non-scorable status is an invalid output, never a reasoning failure."
                      >
                        <CompositionBars
                          data={errors.map(([label, count]) => ({
                            label: label.replace(/_/g, " "),
                            count,
                          }))}
                          total={errors.reduce((sum, [, count]) => sum + count, 0)}
                          unit="failures"
                        />
                      </Panel>
                    );
                  })}
                </div>
              </Section>

              {research.comparisons.length > 0 ? (
                <Section
                  index={sectionIndex(4)}
                  title="Paired comparison"
                  note="common task subset only"
                  lede="Paired comparisons require compatible input modes and identical task IDs. Only the common scorable subset contributes to the paired statistic."
                >
                  <div className="table-wrap">
                    <table className="table--lead">
                      <thead>
                        <tr>
                          <th scope="col">Comparison</th>
                          <th scope="col" className="num">
                            Common
                          </th>
                          <th scope="col" className="num">
                            A only
                          </th>
                          <th scope="col" className="num">
                            B only
                          </th>
                          <th scope="col" className="num">
                            Difference
                          </th>
                          <th scope="col" className="num">
                            95% CI
                          </th>
                          <th scope="col" className="num">
                            McNemar p
                          </th>
                          <th scope="col" className="num">
                            Verdict
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {research.comparisons.map((comparison) => (
                          <tr key={`${comparison.model_a}-${comparison.model_b}`}>
                            <td>
                              <span className="mono">{comparison.model_a}</span>
                              <span className="faint"> vs </span>
                              <span className="mono">{comparison.model_b}</span>
                            </td>
                            <td className="num">{comparison.common_tasks}</td>
                            <td className="num">{comparison.a_only}</td>
                            <td className="num">{comparison.b_only}</td>
                            <td className="num">
                              {formatPercent(comparison.difference, 1)}
                            </td>
                            <td className="num faint">
                              {comparison.ci_low === null || comparison.ci_high === null
                                ? "\u2014"
                                : `${Math.round(comparison.ci_low * 100)}\u2013${Math.round(
                                    comparison.ci_high * 100,
                                  )}%`}
                            </td>
                            <td className="num faint">{comparison.mcnemar_p.toFixed(3)}</td>
                            <td className="num">
                              {comparison.comparable ? (
                                <Badge tone={comparison.mcnemar_p < 0.05 ? "info" : "neutral"} dot>
                                  {comparison.mcnemar_p < 0.05 ? "significant" : "not significant"}
                                </Badge>
                              ) : (
                                <Badge tone="warning" dot>
                                  not comparable
                                </Badge>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="chart__caption">
                    McNemar&rsquo;s test uses only the discordant pairs, which is the information a
                    paired design provides. A common subset below 10 tasks is marked not comparable
                    rather than presented as a finding.
                  </p>
                </Section>
              ) : null}
              <Section index={sectionIndex(4 + comparisonSections)} title="Historical experiments" note="archive, never active results">
                {dataset.history.map((entry) => <div key={entry.run_id}>
                  <h3>{entry.label}</h3><p className="chart__caption"><code>{entry.run_id}</code> · {entry.task_count} tasks per mode. Historical status classifications are preserved.</p>
                  <div className="table-wrap"><table><thead><tr><th>Mode</th><th className="num">Correct / scorable</th><th className="num">Requested</th></tr></thead><tbody>
                    {entry.models.map((model) => <tr key={model.name}><td>{model.name}</td><td className="num">{model.metrics.correct}/{model.metrics.scorable}</td><td className="num">{model.metrics.total_tasks}</td></tr>)}
                  </tbody></table></div>
                </div>)}
              </Section>
              <Section index={sectionIndex(5 + comparisonSections)} title="Run artifacts" note="redacted public downloads">
                <p className="prose">All downloads identify the run and dataset fingerprint. Test answers, correctness-linked predictions and raw responses remain evaluator-only.</p>
                <div className="row">{[["metrics.json", "Metrics JSON"], ["predictions.csv", "Predictions CSV"], ["predictions.jsonl", "Predictions JSONL"], ["validation.json", "Validation report"], ["counterfactuals.json", "Counterfactual report"], ["research/", "Research HTML"]].map(([file, label]) => <a className="button" key={file} href={`/reports/${file}`}>{label}</a>)}</div>
                <p className="prose" style={{ marginTop: "var(--space-4)" }}>Submission materials: <a href="/submission/OpsSight_Submission.pptx">PowerPoint</a> · <a href="/submission/OpsSight_Innodata_Final_Submission.pdf">PDF</a> · <a href="/submission/OpsSight_Demo.mp4">Captioned app walkthrough</a>.</p>
              </Section>

              <Section
                index={sectionIndex(6 + comparisonSections)}
                title="Reproducibility"
                note="run manifest"
                lede="A result without its environment is an anecdote. The manifest records the code version, dependency versions, dataset fingerprint and per-model settings, so a reader can tell whether two results are comparable and can re-run one."
              >
                <div className="table-wrap">
                  <table className="table--lead">
                    <tbody>
                      <tr>
                        <td>Run</td>
                        <td className="mono">{research.manifest.run_id}</td>
                      </tr>
                      <tr>
                        <td>Created</td>
                        <td className="mono">{research.manifest.created_at}</td>
                      </tr>
                      <tr>
                        <td>Git commit</td>
                        <td className="mono">{research.manifest.git_commit ?? "not a repository"}</td>
                      </tr>
                      <tr>
                        <td>Python</td>
                        <td className="mono">{research.manifest.python_version}</td>
                      </tr>
                      <tr>
                        <td>Dataset fingerprint</td>
                        <td className="mono">{research.manifest.dataset_fingerprint}</td>
                      </tr>
                      <tr>
                        <td>Tasks</td>
                        <td className="num">{research.manifest.task_count}</td>
                      </tr>
                      <tr>
                        <td>Seed</td>
                        <td className="num">{research.manifest.seed ?? "\u2014"}</td>
                      </tr>
                      <tr>
                        <td>Dependencies</td>
                        <td className="faint mono" style={{ fontSize: 10.5 }}>
                          {Object.entries(research.manifest.dependencies)
                            .map(([name, version]) => `${name} ${version}`)
                            .join(" \u00b7 ")}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </Section>
            </>
          ) : null}
        </>
      ) : null}
    </>
  );
}
