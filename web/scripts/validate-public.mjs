export function validatePublicData(data) {
  if (!data.benchmark || data.summary.taskCount !== data.benchmark.task_count || data.tasks.length !== data.benchmark.task_count) {
    throw new Error("Prepared benchmark manifest does not match the task set");
  }
  for (const task of data.tasks) {
    if (!["development", "validation", "test"].includes(task.split)) throw new Error(`Missing split: ${task.taskId}`);
    if (task.split === "test") {
      for (const key of ["answer", "trace", "evidence", "seed", "difficultyScore"]) {
        if (key in task) throw new Error(`Held-out leakage: ${task.taskId}.${key}`);
      }
      if (task.access !== "protected_test") throw new Error(`Missing access policy: ${task.taskId}`);
    }
  }
  for (const model of data.models) {
    const canonical = data.research.models.find((entry) => entry.model === model.name);
    if (!canonical || JSON.stringify(canonical.metrics) !== JSON.stringify(model.metrics)) throw new Error(`Stale metrics: ${model.name}`);
    if ("confusion" in model.metrics) throw new Error(`Private confusion matrix: ${model.name}`);
  }
}
