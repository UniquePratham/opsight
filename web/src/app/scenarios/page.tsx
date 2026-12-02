import type { Metadata } from "next";
import { dataset, scenarioImage } from "@/data";
import { Badge, Section, Stat, StatStrip } from "@/components/ui";

export const metadata: Metadata = {
  title: "Scenarios",
  description: `All ${dataset.summary.scenarioCount} generated dashboards across six layouts, four themes and three resolutions.`,
};

export default function ScenariosPage() {
  const { scenarios, summary } = dataset;

  return (
    <>
      <header style={{ marginBottom: 28 }}>
        <p className="eyebrow">Dataset</p>
        <h1 style={{ margin: "8px 0 12px" }}>Scenarios</h1>
        <p className="lede">
          Each scenario is a validated structured record: equipment, readings, thresholds,
          alarms, history and production. The dashboard is one projection of it; the questions
          are another. Layouts are materially different information architectures, not re-skins.
        </p>
      </header>

      <StatStrip>
        <Stat label="Scenarios" value={String(summary.scenarioCount)} />
        <Stat label="Layouts" value={String(Object.keys(summary.layouts).length)} />
        <Stat label="Themes" value={String(Object.keys(summary.themes).length)} />
        <Stat label="Resolutions" value={String(Object.keys(summary.resolutions).length)} />
      </StatStrip>

      <Section title="Layout distribution" aside={<span className="dim">scenarios per layout</span>}>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Layout</th>
                <th scope="col" className="num">
                  Scenarios
                </th>
                <th scope="col" className="num">
                  Tasks
                </th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(summary.layouts).map(([layout, count]) => (
                <tr key={layout}>
                  <td className="mono">{layout}</td>
                  <td className="num">{count}</td>
                  <td className="num dim">
                    {dataset.tasks.filter((task) => task.layout === layout).length}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="All scenarios">
        <div className="task-grid">
          {scenarios.map((scenario) => (
            <article className="task-card" key={scenario.scenarioId} id={scenario.scenarioId}>
              <img
                className="task-card__image"
                src={scenarioImage(scenario)}
                alt={`${scenario.facility}, ${scenario.area}, ${scenario.layout} layout`}
                width={640}
                height={360}
                loading="lazy"
                decoding="async"
              />
              <div className="task-card__body">
                <div className="task-card__meta">
                  <span className="mono">{scenario.scenarioId}</span>
                  <span aria-hidden="true">&middot;</span>
                  <span>{scenario.layout}</span>
                  <Badge tone="neutral">{scenario.theme}</Badge>
                </div>
                <p style={{ fontSize: 13, color: "var(--text)" }}>
                  {scenario.facility}
                  <span className="dim"> &middot; {scenario.area}</span>
                </p>
                <div className="task-card__foot">
                  <span>
                    {scenario.equipmentCount} equipment &middot; {scenario.alarmCount} alarms
                  </span>
                  <span>{scenario.resolution}</span>
                </div>
              </div>
            </article>
          ))}
        </div>
      </Section>
    </>
  );
}
