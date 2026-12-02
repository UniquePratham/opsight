"use client";

import { motion, useReducedMotion } from "framer-motion";

const STAGES = [
  { id: "scenario", label: "Scenario", detail: "seeded, validated", accent: false },
  { id: "render", label: "Render", detail: "Playwright \u2192 PNG", accent: false },
  { id: "question", label: "Question", detail: "19 templates", accent: false },
  { id: "answer", label: "Answer", detail: "oracle, no LLM", accent: false },
  { id: "validate", label: "Validate", detail: "re-derived from DOM", accent: true },
];

/**
 * The five-stage pipeline as a real diagram.
 *
 * Each stage is a node with its own label and detail; the connectors are drawn
 * between nodes rather than implied by spacing. The validation stage is the only
 * one in the accent colour, because it is the one that can reject a task.
 */
export function PipelineDiagram() {
  const reduced = useReducedMotion();

  return (
    <div
      className="pipeline"
      role="img"
      aria-label="Five-stage pipeline: scenario, render, question, answer, validate"
    >
      <ol className="pipeline__list">
        {STAGES.map((stage, index) => (
          <li key={stage.id} className="pipeline__item">
            <motion.div
              className={`pipeline__node${stage.accent ? " pipeline__node--accent" : ""}`}
              initial={reduced ? false : { opacity: 0, y: 8 }}
              whileInView={reduced ? undefined : { opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.35, delay: index * 0.08 }}
            >
              <span className="pipeline__index">{index + 1}</span>
              <span className="pipeline__label">{stage.label}</span>
              <span className="pipeline__detail">{stage.detail}</span>
            </motion.div>
            {index < STAGES.length - 1 ? (
              <span className="pipeline__connector" aria-hidden="true">
                <svg width="24" height="10" viewBox="0 0 24 10" fill="none">
                  <path d="M0 5h18" stroke="currentColor" strokeWidth="1.5" />
                  <path d="M17 1.5 21.5 5 17 8.5" stroke="currentColor" strokeWidth="1.5" fill="none" />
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
 * The two views of one scenario, which is the design decision the project rests on.
 */
export function TwoViewsDiagram() {
  const reduced = useReducedMotion();

  return (
    <div
      className="two-views"
      role="img"
      aria-label="Scenario projects to ScenarioView; the same oracle runs over both"
    >
      <motion.div
        className="two-views__box two-views__box--source"
        initial={reduced ? false : { opacity: 0 }}
        whileInView={reduced ? undefined : { opacity: 1 }}
        viewport={{ once: true }}
        transition={{ duration: 0.35 }}
      >
        <span className="two-views__title">Scenario</span>
        <span className="two-views__body">Authoritative ground truth. Never shown to a model.</span>
      </motion.div>

      <div className="two-views__arrow" aria-hidden="true">
        <svg width="100%" height="34" viewBox="0 0 200 34" preserveAspectRatio="none">
          <path d="M100 0v22" stroke="currentColor" strokeWidth="1.5" strokeDasharray="3 3" />
          <path d="M95 20l5 6 5-6" stroke="currentColor" strokeWidth="1.5" fill="none" />
        </svg>
        <span className="two-views__arrow-label">projection</span>
      </div>

      <motion.div
        className="two-views__box two-views__box--derived"
        initial={reduced ? false : { opacity: 0 }}
        whileInView={reduced ? undefined : { opacity: 1 }}
        viewport={{ once: true }}
        transition={{ duration: 0.35, delay: 0.15 }}
      >
        <span className="two-views__title">ScenarioView</span>
        <span className="two-views__body">
          Only what was painted: DOM text, chart geometry, schematic order.
        </span>
      </motion.div>

      <div className="two-views__verdict">
        <span className="two-views__verdict-mark" aria-hidden="true">
          =
        </span>
        <span>
          The same oracle runs over both. Agreement is the operational definition of
          &ldquo;the answer is visible in the image&rdquo;.
        </span>
      </div>
    </div>
  );
}
