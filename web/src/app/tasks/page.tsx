import type { Metadata } from "next";
import { TaskBrowser } from "@/components/TaskBrowser";
import { PageHead } from "@/components/ui";
import { dataset } from "@/data";

export const metadata: Metadata = {
  title: "Tasks",
  description: `Browse all ${dataset.summary.taskCount} generated visual-reasoning tasks with their reference answers and evidence.`,
};

export default function TasksPage() {
  return (
    <>
      <PageHead
        eyebrow="Dataset"
        title="Tasks"
        lede="Every task is a four-option multiple-choice question over a generated dashboard. The reference answer was computed by the oracle before any model saw the image, then re-derived from the rendered page during validation."
      />
      <div style={{ marginTop: "var(--space-6)" }}>
        <TaskBrowser />
      </div>
    </>
  );
}
