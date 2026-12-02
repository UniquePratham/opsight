"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Download, Loader2, Play, RotateCcw } from "lucide-react";
import { runPipeline, type PipelineResult } from "@/lib/opsight/pipeline";
import { renderDashboard } from "@/lib/opsight/renderer";
import { paintedAnswer } from "@/lib/opsight/validation";
import { FAMILY_LABELS, type Family, type Scenario, type TaskPackage } from "@/lib/opsight/types";

type Status = "idle" | "running" | "done" | "error";

const PRESETS = [
  { label: "Quick", count: 4, tasks: 3, note: "4 scenarios, 12 tasks" },
  { label: "Standard", count: 12, tasks: 3, note: "12 scenarios, 36 tasks" },
  { label: "Full", count: 40, tasks: 3, note: "40 scenarios, 120 tasks" },
] as const;

export function Studio() {
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PipelineResult | null>(null);
  const [seed, setSeed] = useState(42);
  const [count, setCount] = useState(12);
  const [tasksPerScenario, setTasksPerScenario] = useState(3);
  const [anomalyRate, setAnomalyRate] = useState(0.25);
  const [selected, setSelected] = useState<string | null>(null);
  const hostRef = useRef<HTMLDivElement>(null);

  const run = useCallback(() => {
    if (!hostRef.current) return;
    setStatus("running");
    setError(null);
    setResult(null);
    setSelected(null);

    // Yield one frame so the button's running state paints before the pipeline blocks.
    requestAnimationFrame(() => {
      try {
        const host = hostRef.current!;
        const output = runPipeline(
          {
            count,
            seed,
            tasksPerScenario,
            anomalyRate,
            historyPoints: 12,
          },
          (scenario: Scenario) => renderDashboard(scenario, host),
        );
        setResult(output);
        setSelected(output.tasks[0]?.task.taskId ?? null);
        setStatus("done");
      } catch (caught) {
        setError((caught as Error).message);
        setStatus("error");
      }
    });
  }, [count, seed, tasksPerScenario, anomalyRate]);

  const selectedTask = useMemo(() => {
    if (!result || !selected) return null;
    for (const run of result.runs) {
      const pkg = run.packages.find((p) => p.task.taskId === selected);
      if (pkg) return { pkg, run };
    }
    return null;
  }, [result, selected]);

  return (
    <div className="studio">
      <div ref={hostRef} aria-hidden="true" />

      {/* Controls ------------------------------------------------------- */}
      <section className="studio__controls">
        <div className="studio__field">
          <label htmlFor="seed">Seed</label>
          <input
            id="seed"
            type="number"
            value={seed}
            min={1}
            onChange={(e) => setSeed(Number(e.target.value) || 1)}
          />
        </div>
        <div className="studio__field">
          <label htmlFor="count">Scenarios</label>
          <input
            id="count"
            type="number"
            value={count}
            min={1}
            max={60}
            onChange={(e) => setCount(Math.max(1, Math.min(60, Number(e.target.value) || 1)))}
          />
        </div>
        <div className="studio__field">
          <label htmlFor="tasks">Tasks per scenario</label>
          <input
            id="tasks"
            type="number"
            value={tasksPerScenario}
            min={1}
            max={6}
            onChange={(e) =>
              setTasksPerScenario(Math.max(1, Math.min(6, Number(e.target.value) || 1)))
            }
          />
        </div>
        <div className="studio__field">
          <label htmlFor="anomaly">Anomaly rate</label>
          <input
            id="anomaly"
            type="number"
            value={anomalyRate}
            min={0}
            max={1}
            step={0.05}
            onChange={(e) => setAnomalyRate(Math.max(0, Math.min(1, Number(e.target.value) || 0)))}
          />
        </div>

        <div className="studio__presets">
          {PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              className="studio__preset"
              onClick={() => setCount(preset.count)}
              title={preset.note}
            >
              {preset.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          className="button button--primary studio__run"
          onClick={run}
          disabled={status === "running"}
        >
          {status === "running" ? (
            <>
              <Loader2 size={14} className="studio__spin" aria-hidden="true" />
              Running
            </>
          ) : (
            <>
              <Play size={14} aria-hidden="true" />
              Run pipeline
            </>
          )}
        </button>
      </section>

      {error ? (
        <div className="studio__error" role="alert">
          <strong>Pipeline failed.</strong> {error}
        </div>
      ) : null}

      {status === "idle" ? (
        <div className="studio__intro">
          <h2>Run the pipeline in this browser</h2>
          <p>
            This is the project itself, not a gallery of its output. Pressing run executes the
            real stages: it generates seeded scenarios, paints each dashboard into a live DOM,
            derives questions, computes every reference answer deterministically, then
            re-derives each answer from what was actually painted.
          </p>
          <p>
            No server is involved. The generator, the oracle and the validator are the same
            algorithms as the Python package, ported to TypeScript so they can run here.
          </p>
        </div>
      ) : null}

      {result ? (
        <>
          {/* Stats ------------------------------------------------------ */}
          <section className="studio__stats">
            <Stat label="Scenarios" value={result.stats.scenarios} />
            <Stat label="Tasks" value={result.stats.tasks} />
            <Stat
              label="Validated"
              value={`${result.stats.valid}/${result.stats.tasks}`}
              tone={result.stats.invalid === 0 ? "success" : "critical"}
            />
            <Stat
              label="Mutations caught"
              value={`${result.mutations.filter((m) => m.detected).length}/${result.mutations.length}`}
              tone={
                result.mutations.every((m) => m.detected) ? "success" : "critical"
              }
            />
            <Stat label="Duration" value={`${Math.round(result.stats.durationMs)} ms`} />
          </section>

          {/* Task list + detail ----------------------------------------- */}
          <section className="studio__split">
            <div className="studio__list">
              <div className="studio__list-head">
                <span>Task</span>
                <span>Family</span>
                <span>Result</span>
              </div>
              <div className="studio__list-body">
                {result.tasks.map((pkg) => {
                  const validation = result.validations.find(
                    (v) => v.taskId === pkg.task.taskId,
                  );
                  return (
                    <button
                      key={pkg.task.taskId}
                      type="button"
                      className={`studio__row${selected === pkg.task.taskId ? " is-active" : ""}`}
                      onClick={() => setSelected(pkg.task.taskId)}
                    >
                      <span className="studio__row-id">{pkg.task.taskId}</span>
                      <span className="studio__row-family">
                        {FAMILY_LABELS[pkg.task.family as Family]}
                      </span>
                      <span
                        className={`studio__row-result ${
                          validation?.valid ? "is-pass" : "is-fail"
                        }`}
                      >
                        {validation?.valid ? "pass" : "fail"}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="studio__detail">
              {selectedTask ? (
                <TaskDetail
                  pkg={selectedTask.pkg}
                  scenario={selectedTask.run.scenario}
                  manifest={selectedTask.run.manifest}
                  validation={result.validations.find(
                    (v) => v.taskId === selectedTask.pkg.task.taskId,
                  )}
                />
              ) : (
                <p className="faint">Select a task.</p>
              )}
            </div>
          </section>

          {/* Mutations -------------------------------------------------- */}
          <section className="studio__mutations">
            <h3>Mutation testing</h3>
            <p className="studio__note">
              Seven deliberate breaks are applied to a task copy. The validator must catch each
              one. A surviving mutation is a blind spot in the validator, which is a real defect
              in the benchmark rather than in the code under test.
            </p>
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
                  {result.mutations.map((mutation) => (
                    <tr key={mutation.name}>
                      <td>
                        <span className="mono">{mutation.name}</span>
                      </td>
                      <td>{mutation.description}</td>
                      <td className="faint">{mutation.caughtBy}</td>
                      <td className="num">
                        <span
                          className={`studio__pill ${
                            mutation.detected ? "is-pass" : "is-fail"
                          }`}
                        >
                          {mutation.detected ? "detected" : "survived"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* A survivor is a blind spot. Name the template that missed it rather than
                leaving the reader to guess which sample failed. */}
            {result.mutations.some((m) => !m.detected) ? (
              <div className="studio__survivors">
                <h4>Survivors</h4>
                <ul>
                  {result.mutationSamples
                    .filter((sample) => !sample.detected)
                    .map((sample) => (
                      <li key={`${sample.mutation}-${sample.taskId}`}>
                        <span className="mono">{sample.mutation}</span> was not caught on{" "}
                        <span className="mono">{sample.taskId}</span> (
                        <span className="mono">{sample.template}</span>, {sample.family})
                      </li>
                    ))}
                </ul>
              </div>
            ) : null}
          </section>

          {/* Export ----------------------------------------------------- */}
          <section className="studio__export">
            <h3>Export</h3>
            <p className="studio__note">
              The dataset is the pipeline&apos;s own output: scenarios, tasks, reference answers
              and validation results, in the same shape the Python package writes.
            </p>
            <div className="row">
              <button type="button" className="button" onClick={() => download(result, "json")}>
                <Download size={13} aria-hidden="true" />
                dataset.json
              </button>
              <button type="button" className="button" onClick={() => download(result, "csv")}>
                <Download size={13} aria-hidden="true" />
                tasks.csv
              </button>
              <button type="button" className="button" onClick={run}>
                <RotateCcw size={13} aria-hidden="true" />
                Re-run
              </button>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: string | number;
  tone?: "success" | "critical";
}) {
  return (
    <div className="studio__stat">
      <span className="studio__stat-label">{label}</span>
      <span
        className={`studio__stat-value${tone ? ` is-${tone}` : ""}`}
      >
        {value}
      </span>
    </div>
  );
}

function TaskDetail({
  pkg,
  scenario,
  manifest,
  validation,
}: {
  pkg: TaskPackage;
  scenario: Scenario;
  manifest: Parameters<typeof paintedAnswer>[2];
  validation?: { valid: boolean; checks: Array<{ name: string; passed: boolean; detail: string }> };
}) {
  const painted = useMemo(() => paintedAnswer(pkg, scenario, manifest), [pkg, scenario, manifest]);

  return (
    <div className="studio__task">
      <div className="studio__task-head">
        <span className="mono studio__task-id">{pkg.task.taskId}</span>
        <span className="faint mono">{pkg.task.template}</span>
        <span className="faint mono">{pkg.task.difficulty}</span>
      </div>

      <p className="studio__question">{pkg.task.question}</p>

      <ol className="studio__options">
        {pkg.task.options.map((option, index) => {
          const correct = option === pkg.groundTruth.correctAnswer;
          return (
            <li key={option} className={correct ? "is-correct" : undefined}>
              <span className="studio__option-key">{String.fromCharCode(65 + index)}</span>
              <span className="mono">{option}</span>
              {correct ? <span className="studio__option-tag">reference</span> : null}
            </li>
          );
        })}
      </ol>

      <div className="studio__trace">
        <h4>How the answer was computed</h4>
        <ul>
          {pkg.groundTruth.calculationTrace.map((line, index) => (
            <li key={index}>{line}</li>
          ))}
        </ul>
      </div>

      <div className="studio__derivation">
        <h4>Independent derivation</h4>
        <p>
          The oracle was re-run over the facts recovered from the painted page.{" "}
          {painted.value === pkg.groundTruth.correctAnswer ? (
            <strong className="is-pass">
              It agrees: &ldquo;{painted.value}&rdquo;.
            </strong>
          ) : (
            <strong className="is-fail">
              It disagrees: painted page yields {painted.value ?? painted.error}, ground truth is
              &ldquo;{pkg.groundTruth.correctAnswer}&rdquo;.
            </strong>
          )}
        </p>
      </div>

      {validation ? (
        <div className="studio__checks">
          <h4>Five checks</h4>
          <ul>
            {validation.checks.map((check) => (
              <li key={check.name}>
                <span className={`studio__pill ${check.passed ? "is-pass" : "is-fail"}`}>
                  {check.passed ? "pass" : "fail"}
                </span>
                <span className="studio__check-name">{check.name}</span>
                <span className="faint">{check.detail}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="studio__meta">
        <span>
          scenario <span className="mono">{scenario.scenarioId}</span>
        </span>
        <span>
          layout <span className="mono">{scenario.layout}</span>
        </span>
        <span>
          theme <span className="mono">{scenario.theme}</span>
        </span>
        <span>
          resolution{" "}
          <span className="mono">
            {scenario.resolution.width}x{scenario.resolution.height}
          </span>
        </span>
        <span>
          seed <span className="mono">{scenario.seed}</span>
        </span>
        <span>
          evidence <span className="mono">{pkg.evidence.length}</span>
        </span>
      </div>
    </div>
  );
}

function download(result: PipelineResult, format: "json" | "csv") {
  let content: string;
  let mime: string;
  let filename: string;

  if (format === "json") {
    content = JSON.stringify(
      {
        generatedAt: new Date().toISOString(),
        options: result.options,
        stats: result.stats,
        scenarios: result.runs.map((run) => run.scenario),
        tasks: result.tasks.map((pkg) => ({
          task: pkg.task,
          groundTruth: pkg.groundTruth,
          evidence: pkg.evidence,
        })),
        validations: result.validations,
        mutations: result.mutations,
      },
      null,
      2,
    );
    mime = "application/json";
    filename = `opsight-dataset-${result.options.seed}.json`;
  } else {
    const header = [
      "task_id",
      "scenario_id",
      "family",
      "template",
      "difficulty",
      "question",
      "option_a",
      "option_b",
      "option_c",
      "option_d",
      "correct_answer",
      "validated",
    ];
    const rows = result.tasks.map((pkg) => {
      const validation = result.validations.find((v) => v.taskId === pkg.task.taskId);
      const escape = (value: string) => `"${value.replace(/"/g, '""')}"`;
      return [
        pkg.task.taskId,
        pkg.task.scenarioId,
        pkg.task.family,
        pkg.task.template,
        pkg.task.difficulty,
        escape(pkg.task.question),
        ...pkg.task.options.map(escape),
        escape(pkg.groundTruth.correctAnswer),
        validation?.valid ? "true" : "false",
      ].join(",");
    });
    content = [header.join(","), ...rows].join("\n");
    mime = "text/csv";
    filename = `opsight-tasks-${result.options.seed}.csv`;
  }

  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}
