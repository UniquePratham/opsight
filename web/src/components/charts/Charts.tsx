"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  ErrorBar,
  LabelList,
  Line,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import type { Rate } from "@/data";
import { axisProps, tooltipProps, useChartAnimation, useChartTokens } from "./tokens";
import { ChartFrame } from "./ChartFrame";

/* ---------------------------------------------------------------------------
 * Accuracy by capability: dot-and-whisker
 *
 * A dot plot is the honest encoding for a proportion with an interval. A bar
 * implies a quantity measured from zero; a proportion with a 95% interval is a
 * point estimate with uncertainty, and the whisker is the part a reader must see.
 *
 * The mark is a thin bar with an ErrorBar rather than a Scatter: Recharts renders
 * ErrorBar reliably on a Bar, and a 3px bar reads as a point at this scale.
 * ------------------------------------------------------------------------- */
export function AccuracyDotPlot({
  data,
  height,
}: {
  data: { label: string; rate: Rate }[];
  height?: number;
}) {
  const tokens = useChartTokens();

  const rows = data
    .filter((item) => item.rate.n > 0 && item.rate.value !== null)
    .map((item) => {
      const value = (item.rate.value ?? 0) * 100;
      const low = (item.rate.ci_low ?? item.rate.value ?? 0) * 100;
      const high = (item.rate.ci_high ?? item.rate.value ?? 0) * 100;
      return {
        label: item.label,
        value: Math.round(value * 10) / 10,
        low: Math.round(low * 10) / 10,
        high: Math.round(high * 10) / 10,
        errorX: [Math.round((value - low) * 10) / 10, Math.round((high - value) * 10) / 10],
        n: item.rate.n,
      };
    })
    .sort((a, b) => b.value - a.value);

  if (rows.length === 0) {
    return <div className="chart-empty">No scorable predictions in this group.</div>;
  }

  const chartHeight = height ?? Math.max(140, rows.length * 34 + 44);

  return (
    <ChartFrame height={chartHeight} label="Accuracy by capability, with 95% confidence intervals">
      <ResponsiveContainer width="100%" height={chartHeight}>
        <ComposedChart
          data={rows}
          layout="vertical"
          margin={{ top: 4, right: 56, bottom: 20, left: 4 }}
        >
          <CartesianGrid horizontal={false} stroke={tokens.grid} />
          <XAxis
            type="number"
            domain={[0, 100]}
            unit="%"
            {...axisProps(tokens)}
            tickFormatter={(value) => `${value}%`}
          />
          <YAxis
            type="category"
            dataKey="label"
            width={150}
            interval={0}
            {...axisProps(tokens)}
            tick={{ fill: tokens.muted, fontSize: 10.5 }}
          />
          <Tooltip
            {...tooltipProps(tokens)}
            formatter={(value, _name, item) => {
              const row = item?.payload as { low: number; high: number; n: number } | undefined;
              if (!row) return [value, "accuracy"];
              return [`${value}% (95% CI ${row.low}\u2013${row.high}%, n=${row.n})`, "accuracy"];
            }}
          />
          <Bar
            dataKey="value"
            barSize={3}
            fill={tokens.accent}
            radius={[0, 1.5, 1.5, 0]}
            isAnimationActive={false}
          >
            <ErrorBar
              dataKey="errorX"
              direction="x"
              width={5}
              strokeWidth={1.25}
              stroke={tokens.muted}
            />
            <LabelList
              dataKey="value"
              position="right"
              formatter={(value) => `${value}%`}
              style={{ fill: tokens.text, fontSize: 10.5, fontFamily: "var(--font-mono)" }}
            />
          </Bar>
        </ComposedChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * Model comparison: accuracy with interval, sample size in the label
 * ------------------------------------------------------------------------- */
export function ModelComparison({
  models,
}: {
  models: { name: string; rate: Rate; scorable: number; total: number }[];
}) {
  const tokens = useChartTokens();
  const animate = useChartAnimation();

  const rows = models
    .filter((model) => model.rate.n > 0 && model.rate.value !== null)
    .map((model) => {
      const value = (model.rate.value ?? 0) * 100;
      const low = (model.rate.ci_low ?? model.rate.value ?? 0) * 100;
      const high = (model.rate.ci_high ?? model.rate.value ?? 0) * 100;
      return {
        label: `${model.name} (n=${model.scorable})`,
        value: Math.round(value * 10) / 10,
        low: Math.round(low * 10) / 10,
        high: Math.round(high * 10) / 10,
        errorX: [Math.round((value - low) * 10) / 10, Math.round((high - value) * 10) / 10],
        scorable: model.scorable,
        total: model.total,
      };
    });

  if (rows.length === 0) {
    return <div className="chart-empty">No model produced a scorable prediction.</div>;
  }

  const chartHeight = Math.max(120, rows.length * 46 + 44);

  return (
    <ChartFrame height={chartHeight} label="Model accuracy with 95% confidence intervals">
      <ResponsiveContainer width="100%" height={chartHeight}>
        <ComposedChart
          data={rows}
          layout="vertical"
          margin={{ top: 4, right: 64, bottom: 20, left: 4 }}
        >
          <CartesianGrid horizontal={false} stroke={tokens.grid} />
          <XAxis
            type="number"
            domain={[0, 100]}
            unit="%"
            {...axisProps(tokens)}
            tickFormatter={(value) => `${value}%`}
          />
          <YAxis
            type="category"
            dataKey="label"
            width={150}
            interval={0}
            {...axisProps(tokens)}
            tick={{ fill: tokens.muted, fontSize: 10.5 }}
          />
          <Tooltip
            {...tooltipProps(tokens)}
            formatter={(value, _name, item) => {
              const row = item?.payload as
                | { low: number; high: number; scorable: number; total: number }
                | undefined;
              if (!row) return [value, "accuracy"];
              return [
                `${value}% (95% CI ${row.low}\u2013${row.high}%) \u00b7 ${row.scorable} of ${row.total} scorable`,
                "accuracy",
              ];
            }}
          />
          <Bar
            dataKey="value"
            barSize={3}
            fill={tokens.accent}
            radius={[0, 1.5, 1.5, 0]}
            isAnimationActive={false}
          >
            <ErrorBar
              dataKey="errorX"
              direction="x"
              width={5}
              strokeWidth={1.25}
              stroke={tokens.muted}
            />
            <LabelList
              dataKey="value"
              position="right"
              formatter={(value) => `${value}%`}
              style={{ fill: tokens.text, fontSize: 10.5, fontFamily: "var(--font-mono)" }}
            />
          </Bar>
        </ComposedChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * Dataset composition: horizontal bars with count and share
 * ------------------------------------------------------------------------- */
export function CompositionBars({
  data,
  total,
  height,
}: {
  data: { label: string; count: number }[];
  total: number;
  height?: number;
}) {
  const tokens = useChartTokens();
  const animate = useChartAnimation();

  const rows = [...data].sort((a, b) => b.count - a.count);
  const chartHeight = height ?? Math.max(140, rows.length * 32 + 36);

  return (
    <ChartFrame height={chartHeight} label="Composition by category">
      <ResponsiveContainer width="100%" height={chartHeight}>
        <BarChart
          data={rows}
          layout="vertical"
          margin={{ top: 4, right: 76, bottom: 4, left: 4 }}
        >
          <CartesianGrid horizontal={false} stroke={tokens.grid} />
          <XAxis type="number" hide domain={[0, "dataMax"]} />
          <YAxis
            type="category"
            dataKey="label"
            width={150}
            interval={0}
            {...axisProps(tokens)}
            tick={{ fill: tokens.muted, fontSize: 10.5 }}
          />
          <Tooltip
            {...tooltipProps(tokens)}
            formatter={(value, _name, item) => {
              const row = item?.payload as { count: number } | undefined;
              const count = row?.count ?? Number(value);
              return [`${count} tasks \u00b7 ${((count / total) * 100).toFixed(1)}%`, "count"];
            }}
          />
          <Bar
            dataKey="count"
            fill={tokens.accent}
            radius={[0, 2, 2, 0]}
            barSize={14}
            isAnimationActive={animate}
            animationDuration={500}
          >
            <LabelList
              dataKey="count"
              position="right"
              formatter={(value) => `${value} \u00b7 ${((Number(value) / total) * 100).toFixed(0)}%`}
              style={{ fill: tokens.muted, fontSize: 10, fontFamily: "var(--font-mono)" }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * Prediction status: stacked bar, one row per model
 * ------------------------------------------------------------------------- */
const STATUS_KEYS = [
  "correct",
  "incorrect",
  "unparseable",
  "timeout",
  "provider_error",
  "unsupported",
] as const;

export function StatusStack({
  models,
}: {
  models: { name: string; counts: Record<string, number>; total: number }[];
}) {
  const tokens = useChartTokens();
  const animate = useChartAnimation();

  const colour: Record<string, string> = {
    correct: tokens.success,
    incorrect: tokens.critical,
    unparseable: tokens.warning,
    timeout: tokens.series[4],
    provider_error: tokens.series[5],
    unsupported: tokens.neutral,
  };

  const rows = models.map((model) => {
    const row: Record<string, number | string> = { name: model.name };
    for (const key of STATUS_KEYS) row[key] = model.counts[key] ?? 0;
    return row;
  });

  const chartHeight = Math.max(110, rows.length * 54 + 40);

  return (
    <ChartFrame height={chartHeight} label="Prediction status distribution">
      <ResponsiveContainer width="100%" height={chartHeight}>
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 12, bottom: 4, left: 4 }}>
          <CartesianGrid horizontal={false} stroke={tokens.grid} />
          <XAxis type="number" {...axisProps(tokens)} />
          <YAxis
            type="category"
            dataKey="name"
            width={92}
            interval={0}
            {...axisProps(tokens)}
            tick={{ fill: tokens.muted, fontSize: 10.5 }}
          />
          <Tooltip {...tooltipProps(tokens)} />
          {STATUS_KEYS.map((key) => (
            <Bar
              key={key}
              dataKey={key}
              stackId="status"
              fill={colour[key]}
              isAnimationActive={animate}
              animationDuration={500}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * Accuracy against sample size
 * ------------------------------------------------------------------------- */
export function AccuracyVsSample({ data }: { data: { label: string; rate: Rate }[] }) {
  const tokens = useChartTokens();
  const animate = useChartAnimation();

  const rows = data
    .filter((item) => item.rate.n > 0 && item.rate.value !== null)
    .map((item) => ({
      label: item.label,
      n: item.rate.n,
      accuracy: Math.round((item.rate.value ?? 0) * 1000) / 10,
    }));

  if (rows.length === 0) {
    return <div className="chart-empty">No scorable predictions.</div>;
  }

  return (
    <ChartFrame height={240} label="Accuracy against sample size">
      <ResponsiveContainer width="100%" height={240}>
        <ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 4 }}>
          <CartesianGrid stroke={tokens.grid} />
          <XAxis
            type="number"
            dataKey="n"
            name="sample size"
            {...axisProps(tokens)}
            label={{
              value: "scorable predictions (n)",
              position: "insideBottom",
              offset: -14,
              fill: tokens.muted,
              fontSize: 10,
            }}
          />
          <YAxis
            type="number"
            dataKey="accuracy"
            name="accuracy"
            domain={[0, 100]}
            unit="%"
            {...axisProps(tokens)}
          />
          <ZAxis type="number" dataKey="n" range={[50, 220]} />
          <Tooltip
            {...tooltipProps(tokens)}
            formatter={(value, name) => [
              name === "accuracy" ? `${value}%` : value,
              String(name),
            ]}
          />
          <Scatter data={rows} fill={tokens.accent} isAnimationActive={animate} />
        </ScatterChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * Latency: median against p95
 * ------------------------------------------------------------------------- */
export function LatencyScatter({
  models,
}: {
  models: { name: string; median: number | null; p95: number | null; n: number }[];
}) {
  const tokens = useChartTokens();
  const animate = useChartAnimation();

  const rows = models
    .filter((model) => model.median !== null)
    .map((model) => ({
      name: model.name,
      median: Math.round(model.median ?? 0),
      p95: Math.round(model.p95 ?? 0),
      n: model.n,
    }));

  if (rows.length === 0) {
    return <div className="chart-empty">No latency recorded.</div>;
  }

  return (
    <ChartFrame height={220} label="Latency, median against p95">
      <ResponsiveContainer width="100%" height={220}>
        <ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 4 }}>
          <CartesianGrid stroke={tokens.grid} />
          <XAxis
            type="number"
            dataKey="median"
            name="median"
            unit=" ms"
            {...axisProps(tokens)}
            label={{
              value: "median latency",
              position: "insideBottom",
              offset: -14,
              fill: tokens.muted,
              fontSize: 10,
            }}
          />
          <YAxis type="number" dataKey="p95" name="p95" unit=" ms" {...axisProps(tokens)} />
          <ZAxis type="number" dataKey="n" range={[70, 200]} />
          <Tooltip
            {...tooltipProps(tokens)}
            formatter={(value, name) => [`${value} ms`, String(name)]}
          />
          <Scatter data={rows} fill={tokens.accent} isAnimationActive={animate} />
        </ScatterChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * A small sparkline for a series
 * ------------------------------------------------------------------------- */
export function Sparkline({ values, height = 36 }: { values: number[]; height?: number }) {
  const tokens = useChartTokens();
  const animate = useChartAnimation();
  const rows = values.map((value, index) => ({ index, value }));

  return (
    <div className="chart" style={{ height }}>
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={rows} margin={{ top: 3, right: 3, bottom: 3, left: 3 }}>
          <Line
            type="monotone"
            dataKey="value"
            stroke={tokens.accent}
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={animate}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
