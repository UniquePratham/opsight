import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { dataset, familyLabel, formatPercent, taskImage } from "@/data";
import { Badge, Panel, difficultyTone } from "@/components/ui";

export function generateStaticParams() {
  return dataset.tasks.map((task) => ({ taskId: task.taskId }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ taskId: string }>;
}): Promise<Metadata> {
  const { taskId } = await params;
  const task = dataset.tasks.find((item) => item.taskId === taskId);
  if (!task) return { title: "Task not found" };
  return { title: task.taskId, description: task.question };
}

export default async function TaskPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  const task = dataset.tasks.find((item) => item.taskId === taskId);
  if (!task) notFound();
  const evidence = task.evidence ?? [];
  const protectedTest = task.access === "protected_test";

  const index = dataset.tasks.findIndex((item) => item.taskId === task.taskId);
  const previous = index > 0 ? dataset.tasks[index - 1] : null;
  const next = index < dataset.tasks.length - 1 ? dataset.tasks[index + 1] : null;

  const model = dataset.models.find((item) => !item.skipped);
  const familyRate = model?.metrics.by_family[task.family];

  return (
    <>
      <nav
        aria-label="Breadcrumb"
        className="faint"
        style={{
          display: "flex",
          alignItems: "center",
          gap: 6,
          fontSize: 11,
          fontFamily: "var(--font-mono)",
          marginBottom: "var(--space-5)",
        }}
      >
        <Link href="/tasks/">Tasks</Link>
        <span aria-hidden="true">/</span>
        <span style={{ color: "var(--text-secondary)" }}>{task.taskId}</span>
      </nav>

      <div className="detail">
        <div>
          <figure style={{ margin: 0 }}>
            <div className="viewer">
              <div className="viewer__toolbar">
                <span>{task.scenarioId}</span>
                <span aria-hidden="true">&middot;</span>
                <span>{task.layout}</span>
                <span aria-hidden="true">&middot;</span>
                <span>{task.theme}</span>
                <span aria-hidden="true">&middot;</span>
                <span>{task.resolution}</span>
                <span style={{ marginLeft: "auto" }} className="faint">
                  {protectedTest ? "test input only" : `${evidence.length} evidence regions`}
                </span>
              </div>
              <img
                src={taskImage(task)}
                alt={`Generated dashboard for ${task.scenarioId}, ${task.layout} layout, ${task.theme} theme`}
                width={1600}
                height={900}
                fetchPriority="high"
              />
              {evidence.map((region) => (
                <span
                  key={region.elementId}
                  className="viewer__box"
                  style={{
                    left: `${region.bbox[0] * 100}%`,
                    top: `${region.bbox[1] * 100}%`,
                    width: `${(region.bbox[2] - region.bbox[0]) * 100}%`,
                    height: `${(region.bbox[3] - region.bbox[1]) * 100}%`,
                  }}
                  title={region.description}
                />
              ))}
            </div>
            <figcaption className="chart__caption">
              {protectedTest
                ? "Test reference, oracle trace and evidence mappings are withheld from this public export. This historical split was previously disclosed; withholding now does not establish an unseen test set."
                : "Evidence regions are outlined. Each box is a painted element the answer depends on, measured from the live DOM during rendering."}
            </figcaption>
          </figure>

          {!protectedTest ? <div style={{ marginTop: "var(--space-6)" }}>
            <Panel title="Evidence regions" aside={`${evidence.length}`} flush>
              <div className="table-wrap table-wrap--flush">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Element</th>
                      <th scope="col">Description</th>
                      <th scope="col" className="num">
                        Bounding box
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {evidence.map((region) => (
                      <tr key={region.elementId}>
                        <td>
                          <span className="mono">{region.elementId}</span>
                        </td>
                        <td>{region.description}</td>
                        <td className="num faint" style={{ fontSize: 10 }}>
                          {region.bbox.map((value) => value.toFixed(3)).join(", ")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          </div> : null}
        </div>

        <div>
          <div className="row" style={{ marginBottom: "var(--space-3)" }}>
            <Badge tone="neutral">{familyLabel(task.family)}</Badge>
            <Badge tone={difficultyTone(task.difficulty)}>{task.difficulty}</Badge>
            <Badge tone={protectedTest ? "warning" : "neutral"}>{protectedTest ? "protected test input" : "public example"}</Badge>
            {task.valid === false ? <Badge tone="critical">rejected by current audit</Badge> : null}
            {/* The family label already reads "Cross-panel" for that family, so
             * the badge would repeat it. */}
            {task.crossPanel && task.family !== "cross_panel" ? (
              <Badge tone="info">cross-panel</Badge>
            ) : null}
          </div>

          <p className="question">{task.question}</p>
          {task.valid === false ? <p className="prose">The current validation audit rejects this historical task. Its archived screenshot is retained for provenance; the task is excluded from the valid-task count.</p> : null}

          <ol className="options">
            {task.options.map((option, optionIndex) => {
              const correct = option === task.answer;
              return (
                <li key={option} className={`option${correct ? " option--correct" : ""}`}>
                  <span className="option__key" aria-hidden="true">
                    {String.fromCharCode(65 + optionIndex)}
                  </span>
                  <span className="option__value">{option}</span>
                  {correct ? (
                    <span className="option__tag">
                      <Badge tone="success" dot>
                        reference answer
                      </Badge>
                    </span>
                  ) : null}
                </li>
              );
            })}
          </ol>

          {!protectedTest ? <Panel title="How the answer was computed">
            <ul className="trace">
              {task.trace?.map((line, traceIndex) => (
                <li key={traceIndex}>{line}</li>
              ))}
            </ul>
          </Panel> : <p className="prose">Scoring runs in the evaluator&apos;s private Python environment after a prediction has been recorded. Public task input: <a href={`/inputs/tasks/${task.taskId}.json`}>JSON</a>.</p>}

          <div style={{ marginTop: "var(--space-4)" }}>
            <Panel title="Task metadata">
              <dl className="kv">
                <dt>Task</dt>
                <dd className="mono">{task.taskId}</dd>
                <dt>Scenario</dt>
                <dd>
                  <Link href={`/scenarios/#${task.scenarioId}`} className="mono">
                    {task.scenarioId}
                  </Link>
                </dd>
                <dt>Template</dt>
                <dd className="mono">{task.template}</dd>
                <dt>Layout</dt>
                <dd>{task.layout}</dd>
                <dt>Theme</dt>
                <dd>{task.theme}</dd>
                <dt>Resolution</dt>
                <dd className="num">{task.resolution}</dd>
                {task.seed !== undefined ? <><dt>Seed</dt><dd className="num">{task.seed}</dd></> : null}
                <dt>Image SHA-256</dt>
                <dd className="mono" style={{ fontSize: 10 }}>
                  {task.imageSha256.slice(0, 32)}&hellip;
                </dd>
                {familyRate ? (
                  <>
                    <dt>Model accuracy on this family</dt>
                    <dd>
                      {formatPercent(familyRate.value)}{" "}
                      <span className="faint">(n={familyRate.n})</span>
                    </dd>
                  </>
                ) : null}
              </dl>
            </Panel>
          </div>

          <nav
            aria-label="Task navigation"
            style={{
              display: "flex",
              justifyContent: "space-between",
              gap: "var(--space-3)",
              marginTop: "var(--space-6)",
              paddingTop: "var(--space-4)",
              borderTop: "1px solid var(--border)",
            }}
          >
            {previous ? (
              <Link className="link-arrow" href={`/tasks/${previous.taskId}/`}>
                <ArrowLeft size={13} strokeWidth={2} aria-hidden="true" />
                {previous.taskId}
              </Link>
            ) : (
              <span />
            )}
            {next ? (
              <Link className="link-arrow" href={`/tasks/${next.taskId}/`}>
                {next.taskId}
                <ArrowRight size={13} strokeWidth={2} aria-hidden="true" />
              </Link>
            ) : (
              <span />
            )}
          </nav>
        </div>
      </div>
    </>
  );
}
