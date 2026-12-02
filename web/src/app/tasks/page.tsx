import type { Metadata } from "next";
import { TaskBrowser } from "@/components/TaskBrowser";
import { dataset } from "@/data";

export const metadata: Metadata = {
  title: "Tasks",
  description: `Browse all ${dataset.summary.taskCount} generated visual-reasoning tasks with their reference answers and evidence.`,
};

export default function TasksPage() {
  return (
    <>
      <header style={{ marginBottom: 28 }}>
        <p className="eyebrow">Dataset</p>
        <h1 style={{ margin: "8px 0 12px" }}>Tasks</h1>
        <p className="lede">
          Every task is a four-option multiple-choice question over a generated dashboard. The
          reference answer was computed by the oracle before any model saw the image, then
          re-derived from the rendered page during validation.
        </p>
      </header>
      <TaskBrowser />
    </>
  );
}
