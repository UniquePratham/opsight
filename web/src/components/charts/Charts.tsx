"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { useReducedMotion } from "framer-motion";
import type { Rate } from "@/data";
import { formatPercent } from "@/data";

/* One palette, matching the CSS tokens. Status colours are semantic only. */
const ACCENT = "#4c9aff";
const OK = "#3fb950";
const WARN = "#d29922";
const BAD = "#f85149";
const MUTED = "#6b7683";
const LINE = "#232a33";
const SURFACE = "#111418";
const TEXT = "#e8edf3";

const AXIS = {
  stroke: LINE,
  tick: { fill: MUTED, fontSize: 11 },
  tickLine: false,
  axisLine: { stroke: LINE },
} as const;

const TOOLTIP_STYLE = {
  background: "#161a1f",
  border: "1px solid #313a45",
  borderRadius: 6,
  fontSize: 12,
  color: TEXT,
  padding: "8px 10px",
} as const;

function accuracyTone(value: number): string {
  if (value >= 0.7) return OK;
  if (value >= 0.4) return WARN;
  return BAD;
}

/** Horizontal bars with the sample size in the label, so no bar is read without its n. */
export function AccuracyBars({
  data,
  height,
}: {
  data: { label: string; rate: Rate }[];
  height?: number;
}) {
  const reduced = useReducedMotion();
  const rows = data.map((item) => ({
    label: item.label,
    accuracy: item.rate.value === null ? 0 : Math.round(item.rate.value * 1000) / 10,
    n: item.rate.n,
    ciLow: item.rate.ci_low === null ? null : Math.round(item.rate.ci_low * 1000) / 10,
    ciHigh: item.rate.ci_high === null ? null : Math.round(item.rate.ci_high * 1000) / 10,
  }));

  return (
    <div style={{ width: "100%", height: height ?? Math.max(160, rows.length * 38) }}>
      <ResponsiveContainer>
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 44, bottom: 4, left: 4 }}>
          <CartesianGrid horizontal={false} stroke={LINE} />
          <XAxis type="number" domain={[0, 100]} {...AXIS} unit="%" />
          <YAxis
            type="category"
            dataKey="label"
            width={150}
            {...AXIS}
            tick={{ fill: MUTED, fontSize: 10 }}
            interval={0}
          />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            cursor={{ fill: "rgba(76,154,255,0.06)" }}
            formatter={(value, _name, item) => {
              const row = item?.payload as
                | { n: number; ciLow: number | null; ciHigh: number | null }
                | undefined;
              const ci =
                row && row.ciLow !== null && row.ciHigh !== null
                  ? ` (95% CI ${row.ciLow}\u2013${row.ciHigh}%)`
                  : "";
              return [`${value}%${ci}`, `n=${row?.n ?? 0}`];
            }}
          />
          <Bar
            dataKey="accuracy"
            radius={[0, 2, 2, 0]}
            isAnimationActive={!reduced}
            animationDuration={600}
          >
            {rows.map((row) => (
              <Cell key={row.label} fill={accuracyTone(row.accuracy / 100)} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** A radar of capability, which is the one place a radar earns its space. */
export function CapabilityRadar({ data }: { data: { label: string; rate: Rate }[] }) {
  const reduced = useReducedMotion();
  const rows = data.map((item) => ({
    label: item.label,
    accuracy: item.rate.value === null ? 0 : Math.round(item.rate.value * 1000) / 10,
    n: item.rate.n,
  }));

  return (
    <div className="chart-fill" style={{ width: "100%", height: "100%", minHeight: 340 }}>
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={rows} outerRadius={150} margin={{ top: 4, right: 8, bottom: 4, left: 8 }}>
          <PolarGrid stroke={LINE} />
          <PolarAngleAxis dataKey="label" tick={{ fill: MUTED, fontSize: 10 }} />
          <PolarRadiusAxis domain={[0, 100]} tick={{ fill: MUTED, fontSize: 9 }} stroke={LINE} />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(value, _name, item) => {
              const row = item?.payload as { n: number } | undefined;
              return [`${value}% (n=${row?.n ?? 0})`, "accuracy"];
            }}
          />
          <Radar
            dataKey="accuracy"
            stroke={ACCENT}
            fill={ACCENT}
            fillOpacity={0.18}
            strokeWidth={2}
            isAnimationActive={!reduced}
            animationDuration={700}
          />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Prediction status as a stacked bar, one row per model. */
export function StatusStack({
  models,
}: {
  models: { name: string; counts: Record<string, number>; total: number }[];
}) {
  const reduced = useReducedMotion();
  const keys = ["correct", "incorrect", "unparseable", "timeout", "provider_error", "unsupported"];
  const colours: Record<string, string> = {
    correct: OK,
    incorrect: BAD,
    unparseable: WARN,
    timeout: "#a371f7",
    provider_error: "#39c5cf",
    unsupported: MUTED,
  };

  const rows = models.map((model) => {
    const row: Record<string, number | string> = { name: model.name };
    for (const key of keys) row[key] = model.counts[key] ?? 0;
    return row;
  });

  return (
    <div style={{ width: "100%", height: Math.max(120, rows.length * 56) }}>
      <ResponsiveContainer>
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 4 }}>
          <CartesianGrid horizontal={false} stroke={LINE} />
          <XAxis type="number" {...AXIS} />
          <YAxis type="category" dataKey="name" width={92} {...AXIS} />
          <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(76,154,255,0.06)" }} />
          <Legend wrapperStyle={{ fontSize: 11, color: MUTED }} />
          {keys.map((key) => (
            <Bar
              key={key}
              dataKey={key}
              stackId="status"
              fill={colours[key]}
              isAnimationActive={!reduced}
              animationDuration={600}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Latency distribution as a scatter of median vs p95, which is honest about spread. */
export function LatencyScatter({
  models,
}: {
  models: { name: string; median: number | null; p95: number | null; n: number }[];
}) {
  const reduced = useReducedMotion();
  const rows = models
    .filter((model) => model.median !== null)
    .map((model) => ({
      name: model.name,
      median: Math.round(model.median ?? 0),
      p95: Math.round(model.p95 ?? 0),
      n: model.n,
    }));

  return (
    <div style={{ width: "100%", height: 240 }}>
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 12, right: 24, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={LINE} />
          <XAxis
            type="number"
            dataKey="median"
            name="median"
            unit=" ms"
            {...AXIS}
            label={{ value: "median latency", position: "insideBottom", offset: -12, fill: MUTED, fontSize: 10 }}
          />
          <YAxis
            type="number"
            dataKey="p95"
            name="p95"
            unit=" ms"
            {...AXIS}
            label={{ value: "p95", angle: -90, position: "insideLeft", fill: MUTED, fontSize: 10 }}
          />
          <ZAxis type="number" dataKey="n" range={[80, 220]} />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(value, name) => [`${value} ms`, String(name)]}
          />
          <Scatter data={rows} fill={ACCENT} isAnimationActive={!reduced} animationDuration={600} />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Accuracy against sample size, which shows how much to trust each cell. */
export function AccuracyVsSample({
  data,
}: {
  data: { label: string; rate: Rate }[];
}) {
  const reduced = useReducedMotion();
  const rows = data
    .filter((item) => item.rate.n > 0 && item.rate.value !== null)
    .map((item) => ({
      label: item.label,
      n: item.rate.n,
      accuracy: Math.round((item.rate.value ?? 0) * 1000) / 10,
    }));

  return (
    <div style={{ width: "100%", height: 260 }}>
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 12, right: 24, bottom: 24, left: 8 }}>
          <CartesianGrid stroke={LINE} />
          <XAxis
            type="number"
            dataKey="n"
            name="sample size"
            {...AXIS}
            label={{ value: "n", position: "insideBottom", offset: -12, fill: MUTED, fontSize: 10 }}
          />
          <YAxis
            type="number"
            dataKey="accuracy"
            name="accuracy"
            domain={[0, 100]}
            unit="%"
            {...AXIS}
          />
          <ZAxis type="number" dataKey="n" range={[60, 260]} />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(value, name) => [name === "accuracy" ? `${value}%` : value, String(name)]}
            labelFormatter={() => ""}
          />
          <Scatter data={rows} fill={ACCENT} isAnimationActive={!reduced} animationDuration={600} />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

/** A sparkline for a series of values, used in the task detail. */
export function Sparkline({ values, height = 40 }: { values: number[]; height?: number }) {
  const reduced = useReducedMotion();
  const rows = values.map((value, index) => ({ index, value }));

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer>
        <LineChart data={rows} margin={{ top: 4, right: 4, bottom: 4, left: 4 }}>
          <Line
            type="monotone"
            dataKey="value"
            stroke={ACCENT}
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={!reduced}
            animationDuration={500}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export { ACCENT, OK, WARN, BAD, MUTED, LINE, SURFACE, TEXT };
