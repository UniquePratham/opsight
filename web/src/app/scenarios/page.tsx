import type { Metadata } from "next";
import Link from "next/link";
import { dataset, scenarioImage } from "@/data";
import { Badge, Metric, Metrics, PageHead, Panel, Section } from "@/components/ui";
import { CompositionBars } from "@/components/charts/Charts";

export const metadata: Metadata = {
  title: "Scenarios",
  description: `All ${dataset.summary.scenarioCount} generated dashboards across six layouts, four themes and three resolutions.`,
};

export default function ScenariosPage() {
  const { scenarios, summary, tasks } = dataset;

  const layoutData = Object.entries(summary.layouts).map(([layout, count]) => ({
    label: layout,
    count,
  }));

  const themeData = Object.entries(summary.themes).map(([theme, count]) => ({
    label: theme,
    count,
  }));

  const resolutionData = Object.entries(summary.resolutions).map(([resolution, count]) => ({
    label: resolution,
    count,
  }));

  return (
    <>
      <PageHead
        eyebrow="Dataset"
        title="Scenarios"
        lede="Each scenario is a validated structured record: equipment, readings, thresholds, alarms, history and production. The dashboard is one projection of it; the questions are another. Layouts are materially different information architectures, not re-skins."
      />

      <Metrics>
        <Metric label="Scenarios" value={summary.scenarioCount} note="seeded, reproducible" />
        <Metric label="Layouts" value={Object.keys(summary.layouts).length} note="materially different" />
        <Metric label="Themes" value={Object.keys(summary.themes).length} note="dark, light, contrast, compact" />
        <Metric label="Resolutions" value={Object.keys(summary.resolutions).length} note="720p to 1600x900" />
      </Metrics>

      <Section title="Distribution" note="scenarios per axis">
        <div className="grid grid--3">
          <Panel title="Layout">
            <CompositionBars data={layoutData} total={summary.scenarioCount} />
          </Panel>
          <Panel title="Theme">
            <CompositionBars data={themeData} total={summary.scenarioCount} />
          </Panel>
          <Panel title="Resolution">
            <CompositionBars data={resolutionData} total={summary.scenarioCount} />
          </Panel>
        </div>
      </Section>

      <Section title="All scenarios" note={`${scenarios.length} dashboards`}>
        <div className="task-grid">
          {scenarios.map((scenario) => {
            const scenarioTasks = tasks.filter((task) => task.scenarioId === scenario.scenarioId);
            return (
              <article className="task-card" key={scenario.scenarioId} id={scenario.scenarioId}>
                <div className="task-card__media">
                  <img
                    src={scenarioImage(scenario)}
                    alt={`${scenario.facility}, ${scenario.area}, ${scenario.layout} layout`}
                    width={640}
                    height={320}
                    loading="lazy"
                    decoding="async"
                  />
                </div>
                <div className="task-card__body">
                  <div className="task-card__meta">
                    <span className="task-card__id">{scenario.scenarioId}</span>
                    <span aria-hidden="true">&middot;</span>
                    <span>{scenario.layout}</span>
                    <Badge tone="neutral">{scenario.theme}</Badge>
                  </div>
                  <p style={{ fontSize: 12.5, color: "var(--text)" }}>
                    {scenario.facility}
                    <span className="faint"> &middot; {scenario.area}</span>
                  </p>
                  <div className="task-card__foot">
                    <span>
                      {scenario.equipmentCount} eq &middot; {scenario.alarmCount} alarms
                    </span>
                    <span>{scenarioTasks.length} tasks</span>
                  </div>
                  {scenarioTasks.length > 0 ? (
                    <Link
                      href={`/tasks/${scenarioTasks[0].taskId}/`}
                      className="button button--sm"
                      style={{ alignSelf: "flex-start" }}
                    >
                      Open first task
                    </Link>
                  ) : null}
                </div>
              </article>
            );
          })}
        </div>
      </Section>
    </>
  );
}
