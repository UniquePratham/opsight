import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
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

  const index = dataset.tasks.findIndex((item) => item.taskId === task.taskId);
  const previous = index > 0 ? dataset.tasks[index - 1] : null;
  const next = index < dataset.tasks.length - 1 ? dataset.tasks[index + 1] : null;

  const model = dataset.models.find((item) => !item.skipped);
  const familyRate = model?.metrics.by_family[task.family];

  return (
    <>
      <nav aria-label="Breadcrumb" className="dim" style={{ fontSize: 12, marginBottom: 20 }}>
        <Link href="/tasks/">Tasks</Link>
        <span aria-hidden="true"> / </span>
        <span className="mono">{task.taskId}</span>
      </nav>

      <div className="detail">
        <div>
          <figure style={{ margin: 0 }}>
            <div className="detail__image">
              <img
                src={taskImage(task)}
                alt={`Generated dashboard for ${task.scenarioId}, ${task.layout} layout, ${task.theme} theme`}
                width={1600}
                height={900}
                fetchPriority="high"
              />
              {task.evidence.map((region) => (
                <span
                  key={region.elementId}
                  className="evidence-box"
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
            <figcaption className="dim" style={{ fontSize: 12, marginTop: 8 }}>
              Evidence regions are outlined. Each box is a painted element the answer depends
              on, measured from the live DOM during rendering.
            </figcaption>
          </figure>

          <div style={{ marginTop: 24 }}>
            <Panel title="Evidence regions">
              <div className="table-wrap" style={{ border: "none" }}>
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
                    {task.evidence.map((region) => (
                      <tr key={region.elementId}>
                        <td>
                          <span className="mono">{region.elementId}</span>
                        </td>
                        <td className="muted">{region.description}</td>
                        <td className="num dim" style={{ fontSize: 11 }}>
                          {region.bbox.map((value) => value.toFixed(3)).join(", ")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          </div>
        </div>

        <div>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 14 }}>
            <Badge tone="neutral">{familyLabel(task.family)}</Badge>
            <Badge tone={difficultyTone(task.difficulty)}>{task.difficulty}</Badge>
            {task.crossPanel ? <Badge tone="neutral">cross-panel</Badge> : null}
          </div>

          <p className="question">{task.question}</p>

          <ol className="options">
            {task.options.map((option, optionIndex) => {
              const correct = option === task.answer;
              return (
                <li key={option} className={`option${correct ? " option--correct" : ""}`}>
                  <span className="option__key" aria-hidden="true">
                    {String.fromCharCode(65 + optionIndex)}
                  </span>
                  <span className="mono">{option}</span>
                  {correct ? (
                    <span style={{ marginLeft: "auto" }}>
                      <Badge tone="ok">reference answer</Badge>
                    </span>
                  ) : null}
                </li>
              );
            })}
          </ol>

          <Panel title="How the answer was computed">
            <ul className="trace">
              {task.trace.map((line, traceIndex) => (
                <li key={traceIndex}>{line}</li>
              ))}
            </ul>
          </Panel>

          <div style={{ marginTop: 16 }}>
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
                <dt>Seed</dt>
                <dd className="num">{task.seed}</dd>
                <dt>Image SHA-256</dt>
                <dd className="mono" style={{ fontSize: 11 }}>
                  {task.imageSha256.slice(0, 32)}&hellip;
                </dd>
                {familyRate ? (
                  <>
                    <dt>Model accuracy on this family</dt>
                    <dd>
                      {formatPercent(familyRate.value)}{" "}
                      <span className="dim">(n={familyRate.n})</span>
                    </dd>
                  </>
                ) : null}
              </dl>
            </Panel>
          </div>

          <nav
            aria-label="Task navigation"
            style={{ display: "flex", justifyContent: "space-between", gap: 12, marginTop: 20 }}
          >
            {previous ? (
              <Link className="button" href={`/tasks/${previous.taskId}/`}>
                &larr; {previous.taskId}
              </Link>
            ) : (
              <span />
            )}
            {next ? (
              <Link className="button" href={`/tasks/${next.taskId}/`}>
                {next.taskId} &rarr;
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
