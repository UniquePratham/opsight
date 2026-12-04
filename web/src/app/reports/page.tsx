import type { Metadata } from "next";
import { dataset, formatPercent } from "@/data";
import { PageHead, Panel, Section, Stat, Strip } from "@/components/ui";

export const metadata: Metadata = {
  title: "Reports",
  description:
    "Every machine-readable artifact behind the benchmark: metrics, validation, counterfactuals, split manifest, reproducibility and submission files.",
};

type Artifact = {
  href: string;
  label: string;
  detail: string;
  kind: "json" | "csv" | "html" | "file";
};

const GROUPS: { title: string; note: string; items: Artifact[] }[] = [
  {
    title: "Evaluation",
    note: "one active run",
    items: [
      { href: "/reports/metrics.json", label: "Metrics", detail: "Accuracy, coverage, intervals and status counts per model.", kind: "json" },
      { href: "/reports/predictions.csv", label: "Predictions (CSV)", detail: "Every prediction with its status. Test-split answers are withheld.", kind: "csv" },
      { href: "/reports/predictions.jsonl", label: "Predictions (JSONL)", detail: "The same records, one JSON object per line.", kind: "json" },
      { href: "/reports/failures.json", label: "Failure examples", detail: "Public incorrect predictions with their question and evidence.", kind: "json" },
    ],
  },
  {
    title: "Validation",
    note: "executed checks",
    items: [
      { href: "/reports/validation.json", label: "Validation report", detail: "Per-task results for all six registered checks.", kind: "json" },
      { href: "/reports/counterfactuals.json", label: "Counterfactuals", detail: "Answer-changing and answer-invariant cases, per family.", kind: "json" },
      { href: "/reports/benchmark_manifest.json", label: "Benchmark manifest", detail: "Version, fingerprint, split counts and distributions.", kind: "json" },
      { href: "/reports/split-manifest.json", label: "Split manifest", detail: "Task and scenario IDs, image and question hashes, overlap audit.", kind: "json" },
      { href: "/reports/review-queue.json", label: "Review queue", detail: "Every flagged task with its status, reviewer and rationale.", kind: "json" },
    ],
  },
  {
    title: "Research",
    note: "human-readable",
    items: [
      { href: "/reports/research/", label: "Research report", detail: "The generated HTML report with the public failure examples.", kind: "html" },
      { href: "/evaluation/", label: "Evaluation page", detail: "The same figures with their denominators and intervals.", kind: "html" },
      { href: "/validation/", label: "Validation page", detail: "Check-by-check results and review status.", kind: "html" },
    ],
  },
  {
    title: "Submission",
    note: "downloadable",
    items: [
      { href: "/submission/OpsSight_Submission.pptx", label: "Solution deck (PPTX)", detail: "Editable, official template, 13 slides with speaker notes.", kind: "file" },
      { href: "/submission/OpsSight_Innodata_Final_Submission.pdf", label: "Solution deck (PDF)", detail: "Rendered from the same deck.", kind: "file" },
      { href: "/submission/OpsSight_Demo.mp4", label: "Demo recording", detail: "Captioned walkthrough of the working application.", kind: "file" },
    ],
  },
];

export default function ReportsPage() {
  const { research, benchmark, activeRunId, frontierRuns } = dataset;
  const validation = research?.validation;
  const fresh = frontierRuns.find((run) => run.label === "fresh-heldout-002");

  return (
    <>
      <PageHead
        eyebrow="Artifacts"
        title="Reports"
        lede="Every figure on this site is read from one of these files at build time. They are published so a reader can check the numbers rather than trust the page."
      />

      <Section index="01" title="What these files describe" note={benchmark.benchmark_version}>
        <Strip>
          <Stat label="Generated" value={benchmark.task_count} note="tasks produced" />
          <Stat label="Accepted" value={validation?.scoring_population ?? "n/a"} note={`${validation?.invalid ?? 0} rejected`} />
          <Stat label="Active run" value={<span className="mono" style={{ fontSize: 12 }}>{activeRunId}</span>} note="one canonical run" small />
          <Stat
            label="Fresh held-out"
            value={fresh ? `${fresh.correct}/${fresh.scorable}` : "n/a"}
            note={fresh ? `${formatPercent(fresh.accuracy.value, 1)} accuracy` : undefined}
          />
        </Strip>
        <p className="chart__caption">
          Generated, accepted and evaluated are three different populations. Metrics are computed over the
          accepted set only; a rejected task never contributes to an accuracy denominator.
        </p>
      </Section>

      {GROUPS.map((group, index) => (
        <Section key={group.title} index={`0${index + 2}`} title={group.title} note={group.note}>
          <div className="grid grid--pairs">
            {group.items.map((item) => (
              <Panel key={item.href} title={item.label} aside={item.kind.toUpperCase()}>
                <p className="prose" style={{ marginBottom: "var(--space-3)" }}>{item.detail}</p>
                <a className="button" href={item.href}>
                  Open
                </a>
              </Panel>
            ))}
          </div>        </Section>
      ))}

      <Section index="06" title="Reproducibility" note="what is recorded">
        <div className="table-wrap">
          <table className="table--lead">
            <thead>
              <tr>
                <th scope="col">Field</th>
                <th scope="col">Value</th>
              </tr>
            </thead>
            <tbody>
              <tr><td>Benchmark version</td><td className="mono">{benchmark.benchmark_version}</td></tr>
              <tr><td>Dataset fingerprint</td><td className="mono">{benchmark.dataset_fingerprint}</td></tr>
              <tr><td>Active run</td><td className="mono">{activeRunId}</td></tr>
              <tr><td>Code commit</td><td className="mono">{research?.manifest.git_commit ?? "not recorded"}</td></tr>
              <tr><td>Python</td><td className="mono">{research?.manifest.python_version ?? "not recorded"}</td></tr>
              <tr><td>Platform</td><td className="mono">{research?.manifest.platform ?? "not recorded"}</td></tr>
              <tr><td>Seed</td><td className="mono">{research?.manifest.seed ?? "not recorded"}</td></tr>
            </tbody>
          </table>
        </div>
        <p className="chart__caption">
          A field shown as “not recorded” was not captured by the run. It is not estimated.
        </p>
      </Section>
    </>
  );
}
