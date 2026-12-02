"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { dataset, familyLabel, familyShort, taskImage, type Task } from "@/data";
import { Badge, difficultyTone } from "@/components/ui";

const PAGE_SIZE = 24;

type SortKey = "taskId" | "family" | "difficulty";

export function TaskBrowser() {
  const [query, setQuery] = useState("");
  const [family, setFamily] = useState<string>("all");
  const [difficulty, setDifficulty] = useState<string>("all");
  const [panel, setPanel] = useState<string>("all");
  const [sort, setSort] = useState<SortKey>("taskId");
  const [visible, setVisible] = useState(PAGE_SIZE);

  const families = useMemo(
    () => Object.keys(dataset.summary.families).sort(),
    [],
  );

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const rows = dataset.tasks.filter((task) => {
      if (family !== "all" && task.family !== family) return false;
      if (difficulty !== "all" && task.difficulty !== difficulty) return false;
      if (panel === "cross" && !task.crossPanel) return false;
      if (panel === "single" && task.crossPanel) return false;
      if (!needle) return true;
      return (
        task.question.toLowerCase().includes(needle) ||
        task.taskId.toLowerCase().includes(needle) ||
        task.template.toLowerCase().includes(needle) ||
        task.answer.toLowerCase().includes(needle)
      );
    });

    const order = { easy: 0, medium: 1, hard: 2 } as Record<string, number>;
    rows.sort((a, b) => {
      if (sort === "family") return a.family.localeCompare(b.family) || a.taskId.localeCompare(b.taskId);
      if (sort === "difficulty")
        return (order[a.difficulty] ?? 9) - (order[b.difficulty] ?? 9) || a.taskId.localeCompare(b.taskId);
      return a.taskId.localeCompare(b.taskId);
    });
    return rows;
  }, [query, family, difficulty, panel, sort]);

  const shown = filtered.slice(0, visible);

  function reset() {
    setQuery("");
    setFamily("all");
    setDifficulty("all");
    setPanel("all");
    setSort("taskId");
    setVisible(PAGE_SIZE);
  }

  const dirty = query !== "" || family !== "all" || difficulty !== "all" || panel !== "all";

  return (
    <>
      <div className="controls" style={{ marginBottom: 20 }}>
        <div className="field">
          <label htmlFor="task-search">Search</label>
          <input
            id="task-search"
            type="search"
            placeholder="Question, task ID, template, answer\u2026"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setVisible(PAGE_SIZE);
            }}
            spellCheck={false}
            autoComplete="off"
          />
        </div>

        <div className="field">
          <label htmlFor="task-family">Family</label>
          <select
            id="task-family"
            value={family}
            onChange={(event) => {
              setFamily(event.target.value);
              setVisible(PAGE_SIZE);
            }}
          >
            <option value="all">All families</option>
            {families.map((name) => (
              <option key={name} value={name}>
                {familyLabel(name)}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="task-difficulty">Difficulty</label>
          <select
            id="task-difficulty"
            value={difficulty}
            onChange={(event) => {
              setDifficulty(event.target.value);
              setVisible(PAGE_SIZE);
            }}
          >
            <option value="all">All</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </div>

        <div className="field">
          <label htmlFor="task-panel">Panels</label>
          <select
            id="task-panel"
            value={panel}
            onChange={(event) => {
              setPanel(event.target.value);
              setVisible(PAGE_SIZE);
            }}
          >
            <option value="all">All</option>
            <option value="cross">Cross-panel</option>
            <option value="single">Single-panel</option>
          </select>
        </div>

        <div className="field">
          <label htmlFor="task-sort">Sort</label>
          <select
            id="task-sort"
            value={sort}
            onChange={(event) => setSort(event.target.value as SortKey)}
          >
            <option value="taskId">Task ID</option>
            <option value="family">Family</option>
            <option value="difficulty">Difficulty</option>
          </select>
        </div>

        {dirty ? (
          <button type="button" className="button" onClick={reset} style={{ alignSelf: "end" }}>
            Clear filters
          </button>
        ) : null}
      </div>

      <p className="dim" style={{ marginBottom: 16, fontSize: 13 }} aria-live="polite">
        {filtered.length} of {dataset.tasks.length} tasks
        {filtered.length > visible ? ` \u00b7 showing first ${visible}` : ""}
      </p>

      {filtered.length === 0 ? (
        <div className="empty">
          No task matches those filters.{" "}
          <button type="button" className="button" onClick={reset} style={{ marginLeft: 8 }}>
            Clear filters
          </button>
        </div>
      ) : (
        <div className="task-grid">
          {shown.map((task) => (
            <TaskCard key={task.taskId} task={task} />
          ))}
        </div>
      )}

      {filtered.length > visible ? (
        <div style={{ display: "flex", justifyContent: "center", marginTop: 24 }}>
          <button
            type="button"
            className="button"
            onClick={() => setVisible((value) => value + PAGE_SIZE)}
          >
            Show {Math.min(PAGE_SIZE, filtered.length - visible)} more
          </button>
        </div>
      ) : null}
    </>
  );
}

function TaskCard({ task }: { task: Task }) {
  return (
    <Link className="task-card" href={`/tasks/${task.taskId}/`}>
      <img
        className="task-card__image"
        src={taskImage(task)}
        alt={`Dashboard for ${task.scenarioId}, ${task.layout} layout`}
        width={640}
        height={360}
        loading="lazy"
        decoding="async"
      />
      <div className="task-card__body">
        <div className="task-card__meta">
          <span className="mono">{task.taskId}</span>
          <span aria-hidden="true">&middot;</span>
          <span>{familyShort(task.family)}</span>
          <Badge tone={difficultyTone(task.difficulty)}>{task.difficulty}</Badge>
          {task.crossPanel ? <Badge tone="neutral">cross-panel</Badge> : null}
        </div>
        <p className="task-card__question">{task.question}</p>
        <div className="task-card__foot">
          <span>{task.layout}</span>
          <span>{task.resolution}</span>
        </div>
      </div>
    </Link>
  );
}
