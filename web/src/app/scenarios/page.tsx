import type { Metadata } from "next";
import Link from "next/link";
import { dataset, familyShort, scenarioImage } from "@/data";
import { PageHead, Panel, Section, Stat, Strip } from "@/components/ui";
import { CompositionBars } from "@/components/charts/Charts";

export const metadata: Metadata = {
  title: "Scenarios",
  description: `All ${dataset.summary.scenarioCount} generated dashboards across six layouts, four themes and three resolutions.`,
};

export default function ScenariosPage() {
  const { scenarios, summary, tasks } = dataset;

  const scenarioCounts = (key: "layout" | "theme" | "resolution") => Object.entries(scenarios.reduce<Record<string, number>>((counts, scenario) => {
    counts[scenario[key]] = (counts[scenario[key]] ?? 0) + 1;
    return counts;
  }, {}));
  const layoutData = scenarioCounts("layout").map(([layout, count]) => ({
    label: layout,
    count,
  }));
  const themeData = scenarioCounts("theme").map(([theme, count]) => ({
    label: theme,
    count,
  }));
  const resolutionData = scenarioCounts("resolution").map(([resolution, count]) => ({
    label: resolution,
    count,
  }));

  return (
    <>
      <PageHead
        eyebrow="Dataset"
        title="Scenarios"
        lede="Each scenario is a validated structured record: equipment, readings, thresholds, alarms, history and production. The dashboard is one projection of it and the questions are another. Layouts are materially different information architectures, not re-skins."
      />

      <Section index="01" title="Generation axes" note="scenarios per axis">
        <Strip>
          <Stat label="Scenarios" value={summary.scenarioCount} note="seeded, reproducible" />
          <Stat
            label="Layouts"
            value={Object.keys(summary.layouts).length}
            note="different architectures"
          />
          <Stat
            label="Themes"
            value={Object.keys(summary.themes).length}
            note="dark, light, contrast, compact"
            small
          />
          <Stat
            label="Resolutions"
            value={Object.keys(summary.resolutions).length}
            note="720p to 1600\u00d7900"
          />
          <Stat
            label="Tasks"
            value={summary.taskCount}
            note={`${(summary.taskCount / summary.scenarioCount).toFixed(1)} per scenario`}
          />
        </Strip>

        <div className="grid grid--3" style={{ marginTop: "var(--space-6)" }}>
          <Panel title="Layout">
            <CompositionBars
              data={layoutData}
              total={summary.scenarioCount}
              unit="scenarios"
              labelWidth={112}
            />
          </Panel>
          <Panel title="Theme">
            <CompositionBars
              data={themeData}
              total={summary.scenarioCount}
              unit="scenarios"
              labelWidth={112}
            />
          </Panel>
          <Panel title="Resolution">
            <CompositionBars
              data={resolutionData}
              total={summary.scenarioCount}
              unit="scenarios"
              labelWidth={112}
            />
          </Panel>
        </div>
      </Section>

      <Section
        index="02"
        title="All scenarios"
        note={`${scenarios.length} records`}
        lede="Each row is one scenario. The thumbnail is the dashboard that was actually rendered for it; the task links open the questions derived from it."
      >
        <div className="records">
          {scenarios.map((scenario) => {
            const scenarioTasks = tasks.filter((task) => task.scenarioId === scenario.scenarioId);
            return (
              <article className="record" key={scenario.scenarioId} id={scenario.scenarioId}>
                <a
                  className="record__thumb"
                  href={scenarioImage(scenario)}
                  aria-label={`Open the full dashboard for ${scenario.scenarioId}`}
                >
                  <img
                    src={scenarioImage(scenario)}
                    alt={`${scenario.facility}, ${scenario.area}, ${scenario.layout} layout`}
                    width={640}
                    height={360}
                    loading="lazy"
                    decoding="async"
                  />
                </a>

                <div className="record__main">
                  <div className="record__id">{scenario.scenarioId}</div>
                  <div className="record__title">
                    {scenario.facility}
                    <span className="faint"> &middot; {scenario.area}</span>
                  </div>
                  <div className="record__meta">
                    <span>{scenario.layout}</span>
                    <span>{scenario.theme}</span>
                    <span>{scenario.resolution}</span>
                    <span>{scenario.complexity}</span>
                  </div>
                </div>

                <div className="record__side">
                  <span>
                    {scenario.protected ? "test image; metadata withheld" : `${scenario.equipmentCount} eq · ${scenario.alarmCount} alarms · ${scenario.anomalyCount} anom`}
                  </span>
                  {scenarioTasks.length > 0 ? (
                    <div className="record__tasks">
                      {scenarioTasks.map((task) => (
                        <Link
                          key={task.taskId}
                          className="record__task-link"
                          href={`/tasks/${task.taskId}/`}
                          title={task.question}
                        >
                          {familyShort(task.family)}
                        </Link>
                      ))}
                    </div>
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
