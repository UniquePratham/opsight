"use client";

const STAGES = [
  { label: "Scenario", detail: "seeded, validated", accent: false },
  { label: "Render", detail: "Playwright \u2192 PNG", accent: false },
  { label: "Question", detail: "19 templates", accent: false },
  { label: "Answer", detail: "oracle, no LLM", accent: false },
  { label: "Validate", detail: "re-derived from DOM", accent: true },
];

/**
 * The five-stage pipeline as a real diagram.
 *
 * Connectors are drawn between nodes rather than implied by spacing, and the
 * validation stage is the only one in the accent colour because it is the one
 * that can reject a task.
 *
 * No entrance animation: a diagram that is invisible until JavaScript runs is a
 * diagram that is invisible when JavaScript is slow or fails. The content is
 * always painted.
 */
export function PipelineDiagram() {
  return (
    <div
      className="pipeline"
      role="img"
      aria-label="Five-stage pipeline: scenario, render, question, answer, validate"
    >
      <ol className="pipeline__list">
        {STAGES.map((stage, index) => (
          <li key={stage.label} className="pipeline__item">
            <div className={`pipeline__node${stage.accent ? " pipeline__node--accent" : ""}`}>
              <span className="pipeline__index">{String(index + 1).padStart(2, "0")}</span>
              <span className="pipeline__label">{stage.label}</span>
              <span className="pipeline__detail">{stage.detail}</span>
            </div>
            {index < STAGES.length - 1 ? (
              <span className="pipeline__connector" aria-hidden="true">
                <svg width="20" height="8" viewBox="0 0 20 8" fill="none">
                  <path d="M0 4h14" stroke="currentColor" strokeWidth="1.25" />
                  <path
                    d="M13 1.5 16.5 4 13 6.5"
                    stroke="currentColor"
                    strokeWidth="1.25"
                    fill="none"
                  />
                </svg>
              </span>
            ) : null}
          </li>
        ))}
      </ol>
      <p className="pipeline__note">
        A validation failure rejects the task rather than shipping it. A layout that omits a
        panel, or a dashboard whose content clips, fails at the source.
      </p>
    </div>
  );
}

/**
 * The two views of one scenario: the design decision the project rests on.
 */
export function TwoViewsDiagram() {
  return (
    <div
      className="two-views"
      role="img"
      aria-label="Scenario projects to ScenarioView; the same oracle runs over both"
    >
      <div className="two-views__box two-views__box--source">
        <span className="two-views__title">
          Scenario
          <span className="two-views__tag">authoritative</span>
        </span>
        <span className="two-views__body">
          The full structured record: equipment, readings, thresholds, alarms, history. Never
          shown to a model.
        </span>
      </div>

      <div className="two-views__arrow" aria-hidden="true">
        <svg width="100%" height="30" viewBox="0 0 200 30" preserveAspectRatio="none">
          <path d="M100 0v18" stroke="currentColor" strokeWidth="1.25" strokeDasharray="3 3" />
          <path d="M96 16l4 5 4-5" stroke="currentColor" strokeWidth="1.25" fill="none" />
        </svg>
        <span className="two-views__arrow-label">projection</span>
      </div>

      <div className="two-views__box two-views__box--derived">
        <span className="two-views__title">
          ScenarioView
          <span className="two-views__tag">recovered</span>
        </span>
        <span className="two-views__body">
          Only what was painted: DOM text, chart geometry inverted through the published axis
          mapping, schematic order from bounding boxes.
        </span>
      </div>

      <div className="two-views__verdict">
        <span className="two-views__verdict-mark" aria-hidden="true">
          =
        </span>
        <span>
          The same deterministic oracle evaluates both views. If the answers disagree, the task
          is rejected because its evidence is not sufficiently visible.
        </span>
      </div>
    </div>
  );
}
