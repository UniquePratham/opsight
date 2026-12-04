"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { dataset, familyLabel, familyShort, taskImage, type Task } from "@/data";
import { Badge, difficultyTone } from "@/components/ui";

const PAGE_SIZE = 30;

type SortKey = "taskId" | "family" | "difficulty";

/**
 * A dense, scannable task list.
 *
 * A grid of identical cards makes 120 tasks feel like 120 products. A list with
 * a thumbnail, an identifier, the question and two metadata columns lets a
 * reader compare tasks, which is what a benchmark browser is for.
 */
export function TaskBrowser() {
  const [query, setQuery] = useState("");
  const [family, setFamily] = useState("all");
  const [difficulty, setDifficulty] = useState("all");
  const [panel, setPanel] = useState("all");
  const [layout, setLayout] = useState("all");
  const [split, setSplit] = useState("all");
  const [validity, setValidity] = useState("all");
  const [sort, setSort] = useState<SortKey>("taskId");
  const [visible, setVisible] = useState(PAGE_SIZE);

  const families = useMemo(() => Object.keys(dataset.summary.families).sort(), []);
  const layouts = useMemo(() => Object.keys(dataset.summary.layouts).sort(), []);
  const splits = useMemo(() => {
    const found = new Set<string>();
    for (const task of dataset.tasks) if (task.split) found.add(task.split);
    return [...found].sort();
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const rows = dataset.tasks.filter((task) => {
      if (family !== "all" && task.family !== family) return false;
      if (difficulty !== "all" && task.difficulty !== difficulty) return false;
      if (layout !== "all" && task.layout !== layout) return false;
      if (panel === "cross" && !task.crossPanel) return false;
      if (panel === "single" && task.crossPanel) return false;
      if (split !== "all" && task.split !== split) return false;
      if (validity === "valid" && task.valid === false) return false;
      if (validity === "invalid" && task.valid !== false) return false;
      if (!needle) return true;
      return (
        task.question.toLowerCase().includes(needle) ||
        task.taskId.toLowerCase().includes(needle) ||
        task.scenarioId.toLowerCase().includes(needle) ||
        task.template.toLowerCase().includes(needle) ||
        (task.answer?.toLowerCase().includes(needle) ?? false)
      );
    });

    const order = { easy: 0, medium: 1, hard: 2 } as Record<string, number>;
    rows.sort((a, b) => {
      if (sort === "family")
        return a.family.localeCompare(b.family) || a.taskId.localeCompare(b.taskId);
      if (sort === "difficulty")
        return (
          (order[a.difficulty] ?? 9) - (order[b.difficulty] ?? 9) ||
          a.taskId.localeCompare(b.taskId)
        );
      return a.taskId.localeCompare(b.taskId);
    });
    return rows;
  }, [query, family, difficulty, panel, layout, split, validity, sort]);

  const shown = filtered.slice(0, visible);
  const dirty =
    query !== "" ||
    family !== "all" ||
    difficulty !== "all" ||
    panel !== "all" ||
    layout !== "all" ||
    split !== "all" ||
    validity !== "all";

  function reset() {
    setQuery("");
    setFamily("all");
    setDifficulty("all");
    setPanel("all");
    setLayout("all");
    setSplit("all");
    setValidity("all");
    setSort("taskId");
    setVisible(PAGE_SIZE);
  }

  return (
    <>
      <div className="controls">
        <div className="field" style={{ flex: "1 1 260px" }}>
          <label className="field__label" htmlFor="task-search">
            Search
          </label>
          <input
            id="task-search"
            className="input input--search"
            type="search"
            placeholder="Question, task ID, scenario, template, answer…"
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
          <label className="field__label" htmlFor="task-family">
            Family
          </label>
          <select
            id="task-family"
            className="select"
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
          <label className="field__label" htmlFor="task-difficulty">
            Difficulty
          </label>
          <select
            id="task-difficulty"
            className="select"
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
          <label className="field__label" htmlFor="task-layout">
            Layout
          </label>
          <select
            id="task-layout"
            className="select"
            value={layout}
            onChange={(event) => {
              setLayout(event.target.value);
              setVisible(PAGE_SIZE);
            }}
          >
            <option value="all">All layouts</option>
            {layouts.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label className="field__label" htmlFor="task-panel">
            Panels
          </label>
          <select
            id="task-panel"
            className="select"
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
          <label className="field__label" htmlFor="task-split">
            Split
          </label>
          <select
            id="task-split"
            className="select"
            value={split}
            onChange={(event) => {
              setSplit(event.target.value);
              setVisible(PAGE_SIZE);
            }}
          >
            <option value="all">All splits</option>
            {splits.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label className="field__label" htmlFor="task-validity">
            Validation
          </label>
          <select
            id="task-validity"
            className="select"
            value={validity}
            onChange={(event) => {
              setValidity(event.target.value);
              setVisible(PAGE_SIZE);
            }}
          >
            <option value="all">All</option>
            <option value="valid">Valid only</option>
            <option value="invalid">Rejected only</option>
          </select>
        </div>

        <div className="field">
          <label className="field__label" htmlFor="task-sort">
            Sort
          </label>
          <select
            id="task-sort"
            className="select"
            value={sort}
            onChange={(event) => setSort(event.target.value as SortKey)}
          >
            <option value="taskId">Task ID</option>
            <option value="family">Family</option>
            <option value="difficulty">Difficulty</option>
          </select>
        </div>

        {dirty ? (
          <button type="button" className="button button--ghost" onClick={reset}>
            Clear filters
          </button>
        ) : null}
      </div>

      <p
        className="faint"
        style={{ margin: "var(--space-3) 0", fontSize: 11, fontFamily: "var(--font-mono)" }}
        aria-live="polite"
      >
        {filtered.length} of {dataset.tasks.length} tasks
        {filtered.length > visible ? ` \u00b7 showing first ${visible}` : ""}
      </p>

      {filtered.length === 0 ? (
        <div className="empty">
          <span className="empty__title">No task matches those filters</span>
          <span>Try a broader search or clear the filters.</span>
          <button type="button" className="button" onClick={reset}>
            Clear filters
          </button>
        </div>
      ) : (
        <div className="tasklist">
          {shown.map((task) => (
            <TaskRow key={task.taskId} task={task} />
          ))}
        </div>
      )}

      {filtered.length > visible ? (
        <div style={{ display: "flex", justifyContent: "center", marginTop: "var(--space-6)" }}>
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

function TaskRow({ task }: { task: Task }) {
  // The question is what a reader scans for, so it leads. Status is one quiet line
  // beneath it: repeating "reference withheld" on all 84 test rows as a badge made the
  // labels louder than the content.
  const status = [
    task.split,
    task.access === "protected_test" ? "reference withheld" : null,
    task.valid === false ? "rejected by audit" : null,
  ]
    .filter(Boolean)
    .join(" \u00b7 ");

  return (
    <Link className="taskrow" href={`/tasks/${task.taskId}/`}>
      <span className="taskrow__thumb">
        <img
          src={taskImage(task)}
          alt={`Dashboard for ${task.scenarioId}, ${task.layout} layout`}
          width={320}
          height={180}
          loading="lazy"
          decoding="async"
        />
      </span>

      <span className="taskrow__main">
        <span className="taskrow__question">{task.question}</span>
        <span className="taskrow__meta">
          <span className="mono">{task.taskId}</span>
          <span className="taskrow__sep" aria-hidden="true">
            /
          </span>
          <span>{familyShort(task.family)}</span>
          <span className="taskrow__sep" aria-hidden="true">
            /
          </span>
          <span>{task.difficulty}</span>
          {task.crossPanel ? (
            <>
              <span className="taskrow__sep" aria-hidden="true">
                /
              </span>
              <span>cross-panel</span>
            </>
          ) : null}
          {status ? (
            <span className={task.valid === false ? "taskrow__status is-rejected" : "taskrow__status"}>
              {status}
            </span>
          ) : null}
        </span>
      </span>

      <span className="taskrow__layout">{task.layout}</span>
    </Link>
  );
}
