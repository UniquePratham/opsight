import type { Metadata } from "next";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { PageHead, Section, Stat, Strip } from "@/components/ui";

export const metadata: Metadata = {
  title: "Review queue",
  description:
    "Every task the validation audit flagged, with its review status, reviewer and rationale. Model inspection is labelled separately from human review.",
};

type Row = {
  task_id: string;
  scenario_id: string;
  family: string;
  split: string;
  question: string;
  flags: string[];
  validation_errors: string[];
  status: "approved" | "rejected" | "needs_adjudication" | "pending";
  decision: string | null;
  reviewer: string | null;
  reviewer_kind: "model" | "human" | null;
  reason: string | null;
  reviewed_at: string | null;
};

type Queue = {
  total: number;
  counts: Record<string, number>;
  human_reviewed: number;
  model_reviewed: number;
  disclosure: string;
  tasks: Row[];
};

const STATUS_LABEL: Record<Row["status"], string> = {
  approved: "Approved",
  rejected: "Rejected",
  needs_adjudication: "Needs adjudication",
  pending: "Pending",
};

function loadQueue(): Queue | null {
  try {
    return JSON.parse(
      readFileSync(join(process.cwd(), "public", "reports", "review-queue.json"), "utf8"),
    ) as Queue;
  } catch {
    return null;
  }
}

export default function ReviewPage() {
  const queue = loadQueue();
  if (!queue) {
    return (
      <>
        <PageHead eyebrow="Method" title="Review queue" lede="The review queue has not been published for this build." />
        <div className="empty" style={{ marginTop: "var(--space-8)" }}>
          <span className="empty__title">No review queue</span>
          <span>Run <code>scripts/build_review_queue.py</code> before building the site.</span>
        </div>
      </>
    );
  }

  const outstanding = queue.tasks.filter((task) => task.status === "needs_adjudication");

  return (
    <>
      <PageHead
        eyebrow="Method"
        title="Review queue"
        lede="Every task the validation audit flagged, with the decision recorded against it. A flag is a question, not an answer: it means the automated checks could not settle the case."
      />

      <Section index="01" title="Status" note={`${queue.total} flagged tasks`}>
        <Strip>
          <Stat label="Flagged" value={queue.total} note="from the validation audit" />
          <Stat label="Approved" value={queue.counts.approved ?? 0} note="by model inspection" />
          <Stat label="Needs adjudication" value={queue.counts.needs_adjudication ?? 0} note="requires a human" />
          <Stat label="Human reviewed" value={queue.human_reviewed} note="actual human decisions" />
        </Strip>
        <p className="chart__caption">{queue.disclosure}</p>
      </Section>

      {outstanding.length > 0 ? (
        <Section
          index="02"
          title="Outstanding cases"
          note="listed first"
          lede="These tasks are already excluded from every metric. Confirming or rejecting them changes no published figure; it decides whether the archived image could ever be reused."
        >
          <div className="table-wrap">
            <table className="table--lead">
              <thead>
                <tr>
                  <th scope="col">Task</th>
                  <th scope="col">Family</th>
                  <th scope="col">Flag</th>
                  <th scope="col">Status</th>
                  <th scope="col">Rationale</th>
                </tr>
              </thead>
              <tbody>
                {outstanding.map((task) => (
                  <tr key={task.task_id}>
                    <td><a className="mono" href={`/tasks/${task.task_id}/`}>{task.task_id}</a></td>
                    <td>{task.family}</td>
                    <td className="faint" style={{ fontSize: 10.5 }}>{task.flags.join(", ")}</td>
                    <td><span className="badge badge--warning">{STATUS_LABEL[task.status]}</span></td>
                    <td className="faint" style={{ fontSize: 11 }}>{task.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      ) : null}

      <Section index="03" title="All flagged tasks" note="decision and reviewer">
        <div className="table-wrap">
          <table className="table--lead">
            <thead>
              <tr>
                <th scope="col">Task</th>
                <th scope="col">Family</th>
                <th scope="col">Status</th>
                <th scope="col">Reviewer</th>
                <th scope="col">Reviewed</th>
              </tr>
            </thead>
            <tbody>
              {queue.tasks.map((task) => (
                <tr key={task.task_id}>
                  <td><a className="mono" href={`/tasks/${task.task_id}/`}>{task.task_id}</a></td>
                  <td>{task.family}</td>
                  <td>
                    <span className={`badge badge--${task.status === "approved" ? "success" : task.status === "rejected" ? "critical" : "warning"}`}>
                      {STATUS_LABEL[task.status]}
                    </span>
                  </td>
                  <td className="faint" style={{ fontSize: 10.5 }}>
                    {task.reviewer ?? "—"}
                    {task.reviewer_kind === "model" ? " (not human)" : ""}
                  </td>
                  <td className="faint mono" style={{ fontSize: 10 }}>
                    {task.reviewed_at ? task.reviewed_at.slice(0, 10) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section index="04" title="What this does not establish">
        <ul className="trace">
          <li>No human has reviewed any task. Every decision above was recorded by model inspection.</li>
          <li>The four outstanding cases need a human to confirm the covered reading before reuse.</li>
          <li>Approval here means the archived image is legible and the reference is verifiable; it is not a claim that the question is interesting or unambiguous.</li>
          <li>The general 30-task review pack is separate and still has zero decisions.</li>
        </ul>
      </Section>
    </>
  );
}
