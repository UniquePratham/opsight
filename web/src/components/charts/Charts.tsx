"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  ErrorBar,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Rate } from "@/data";
import { axisProps, tooltipProps, useChartTokens } from "./tokens";
import { ChartFrame } from "./ChartFrame";

/* ---------------------------------------------------------------------------
 * Every chart in this file sets `isAnimationActive={false}`.
 *
 * Recharts animates a bar by growing it from zero width. A full-page screenshot
 * resizes the viewport, the ResizeObserver fires, and the animation restarts —
 * so the captured page shows empty plot areas while the DOM holds correct
 * geometry. The same thing happens to a real visitor who resizes the window or
 * rotates a phone. A research figure is a measurement, not an entrance effect:
 * it is drawn at its final size on the first frame.
 * ------------------------------------------------------------------------- */

const pct = (value: number) => `${Math.round(value * 10) / 10}%`;

/**
 * A share of a total, at one decimal place.
 *
 * One decimal is the rule everywhere a share is shown, because whole-number rounding makes
 * six categories that sum to 100% display as 101%. A share below 0.05% is shown as "<0.1%"
 * rather than "0.0%", so a real count of 1 is never rendered as nothing.
 */
const share = (count: number, total: number): string => {
  if (total <= 0) return "\u2014";
  const value = (count / total) * 100;
  if (value > 0 && value < 0.05) return "<0.1%";
  return `${value.toFixed(1)}%`;
};

/**
 * A category axis that never wraps its labels.
 *
 * Recharts splits a long category label into multiple `<tspan>`s when it thinks the label
 * exceeds the axis width. The split is invisible in the DOM (`textContent` still reads
 * "OCR and identification") but renders as "OCR andidentification" when the tspans are
 * painted without the expected line break. Supplying a custom tick that emits one `<text>`
 * removes the wrapping entirely, and the axis width is sized to the longest label so
 * nothing is clipped either.
 */
function CategoryTick({
  x,
  y,
  payload,
  fill,
  fontSize,
}: {
  x?: number;
  y?: number;
  payload?: { value: string };
  fill: string;
  fontSize: number;
}) {
  return (
    <text
      x={x}
      y={y}
      dy={3}
      textAnchor="end"
      fill={fill}
      fontSize={fontSize}
      style={{ fontFamily: "var(--font-sans)" }}
    >
      {payload?.value}
    </text>
  );
}

/** Width needed for the longest label at 10px, plus the tick gap. */
function categoryAxisWidth(labels: string[], fontSize = 10): number {
  const longest = labels.reduce((max, label) => Math.max(max, label.length), 0);
  // 0.55em per character is a safe average for a proportional sans at this size.
  return Math.ceil(longest * fontSize * 0.55) + 14;
}

/* ---------------------------------------------------------------------------
 * Accuracy with a Wilson interval: dot-and-whisker.
 *
 * A dot plot is the honest encoding for a proportion with an interval. A bar
 * implies a quantity measured from zero; a proportion with a 95% interval is a
 * point estimate with uncertainty, and the whisker is the part a reader must
 * see. The mark is a 3px bar carrying an ErrorBar because Recharts renders
 * ErrorBar reliably on a Bar and not inside a Scatter.
 * ------------------------------------------------------------------------- */
export function IntervalDotPlot({
  data,
  height,
  label,
  rightPad = 62,
  showUnavailable = false,
}: {
  data: { label: string; rate: Rate }[];
  height?: number;
  label: string;
  rightPad?: number;
  showUnavailable?: boolean;
}) {
  const tokens = useChartTokens();

  const scorable = data.filter((item) => item.rate.n > 0 && item.rate.value !== null);
  const unavailable = showUnavailable
    ? data.filter((item) => item.rate.n === 0 || item.rate.value === null)
    : [];

  const rows = scorable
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

  const chartHeight = height ?? Math.max(120, rows.length * 30 + 40);

  return (
    <>
      <ChartFrame height={chartHeight} label={label}>
        <ResponsiveContainer width="100%" height={chartHeight}>
          <ComposedChart
            data={rows}
            layout="vertical"
            margin={{ top: 4, right: rightPad, bottom: 18, left: 0 }}
          >
            <CartesianGrid horizontal={false} stroke={tokens.grid} />
            <XAxis
              type="number"
              domain={[0, 100]}
              ticks={[0, 25, 50, 75, 100]}
              {...axisProps(tokens)}
              tickFormatter={pct}
            />
            <YAxis
              type="category"
              dataKey="label"
              width={categoryAxisWidth(rows.map((r) => r.label))}
              interval={0}
              {...axisProps(tokens)}
              tick={<CategoryTick fill={tokens.muted} fontSize={10} />}
            />
            <Tooltip
              {...tooltipProps(tokens)}
              formatter={(value, _name, item) => {
                const row = item?.payload as { low: number; high: number; n: number } | undefined;
                if (!row) return [pct(Number(value)), "accuracy"];
                return [
                  `${pct(Number(value))} \u00b7 95% CI ${row.low}\u2013${row.high}% \u00b7 n=${row.n}`,
                  "accuracy",
                ];
              }}
            />
            <Bar dataKey="value" barSize={3} fill={tokens.accent} isAnimationActive={false}>
              <ErrorBar
                dataKey="errorX"
                direction="x"
                width={4}
                strokeWidth={1.1}
                stroke={tokens.muted}
              />
              <LabelList
                dataKey="value"
                position="right"
                formatter={(value) => pct(Number(value))}
                style={{
                  fill: tokens.text,
                  fontSize: 10,
                  fontFamily: "var(--font-mono)",
                }}
              />
            </Bar>
          </ComposedChart>
        </ResponsiveContainer>
      </ChartFrame>

      {/* A 0% result has no bar to draw, so without this the row reads as missing data
          rather than as a measured zero. The count is what distinguishes the two. */}
      {rows.some((row) => row.value === 0) ? (
        <p className="chart__caption">
          Measured zero, not missing:{" "}
          {rows
            .filter((row) => row.value === 0)
            .map((row) => `${row.label} (0 of ${row.n})`)
            .join(", ")}
          . The bar has no length at 0%, so the count is stated here.
        </p>
      ) : null}

      {unavailable.length > 0 ? (
        <p className="chart__caption">
          Unavailable, not zero:{" "}
          <span className="mono">{unavailable.map((item) => item.label).join(", ")}</span>. No
          scorable prediction exists in these groups, so no accuracy can be reported.
        </p>
      ) : null}
    </>
  );
}

/* ---------------------------------------------------------------------------
 * Model comparison: the same dot plot, with the denominator in the row label.
 * ------------------------------------------------------------------------- */
export function ModelComparison({
  models,
}: {
  models: { name: string; rate: Rate; scorable: number; total: number }[];
}) {
  const tokens = useChartTokens();

  const rows = models
    .filter((model) => model.rate.n > 0 && model.rate.value !== null)
    .map((model) => {
      const value = (model.rate.value ?? 0) * 100;
      const low = (model.rate.ci_low ?? model.rate.value ?? 0) * 100;
      const high = (model.rate.ci_high ?? model.rate.value ?? 0) * 100;
      return {
        label: model.name,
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

  const chartHeight = Math.max(96, rows.length * 44 + 40);

  return (
    <ChartFrame height={chartHeight} label="Model accuracy with 95% confidence intervals">
      <ResponsiveContainer width="100%" height={chartHeight}>
        <ComposedChart
          data={rows}
          layout="vertical"
          margin={{ top: 4, right: 62, bottom: 18, left: 0 }}
        >
          <CartesianGrid horizontal={false} stroke={tokens.grid} />
          <XAxis
            type="number"
            domain={[0, 100]}
            ticks={[0, 25, 50, 75, 100]}
            {...axisProps(tokens)}
            tickFormatter={pct}
          />
          <YAxis
            type="category"
            dataKey="label"
            width={92}
            interval={0}
            {...axisProps(tokens)}
            tick={{ fill: tokens.text, fontSize: 11 }}
          />
          <Tooltip
            {...tooltipProps(tokens)}
            formatter={(value, _name, item) => {
              const row = item?.payload as
                | { low: number; high: number; scorable: number; total: number }
                | undefined;
              if (!row) return [pct(Number(value)), "accuracy"];
              return [
                `${pct(Number(value))} \u00b7 95% CI ${row.low}\u2013${row.high}% \u00b7 ${row.scorable} of ${row.total} scorable`,
                "accuracy",
              ];
            }}
          />
          <Bar dataKey="value" barSize={3} fill={tokens.accent} isAnimationActive={false}>
            <ErrorBar
              dataKey="errorX"
              direction="x"
              width={4}
              strokeWidth={1.1}
              stroke={tokens.muted}
            />
            <LabelList
              dataKey="value"
              position="right"
              formatter={(value) => pct(Number(value))}
              style={{ fill: tokens.text, fontSize: 10, fontFamily: "var(--font-mono)" }}
            />
          </Bar>
        </ComposedChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * Composition: horizontal bars on a sequential ramp.
 *
 * The categories are ordered by count, so the ramp encodes rank rather than
 * identity. Six competing hues would imply six unrelated things; one hue in six
 * steps says "these are the same measure, sorted".
 * ------------------------------------------------------------------------- */
export function CompositionBars({
  data,
  total,
  height,
  unit = "tasks",
  labelWidth,
}: {
  data: { label: string; count: number }[];
  total: number;
  height?: number;
  unit?: string;
  labelWidth?: number;
}) {
  const tokens = useChartTokens();

  const rows = [...data].sort((a, b) => b.count - a.count);
  const chartHeight = height ?? Math.max(120, rows.length * 26 + 24);

  return (
    <ChartFrame height={chartHeight} label={`Composition by category, in ${unit}`}>
      <ResponsiveContainer width="100%" height={chartHeight}>
        <BarChart
          data={rows}
          layout="vertical"
          margin={{ top: 2, right: 78, bottom: 2, left: 0 }}
          barCategoryGap="28%"
        >
          <XAxis type="number" hide domain={[0, "dataMax"]} />
          <YAxis
            type="category"
            dataKey="label"
            width={labelWidth ?? categoryAxisWidth(rows.map((r) => r.label))}
            interval={0}
            {...axisProps(tokens)}
            tick={<CategoryTick fill={tokens.muted} fontSize={10} />}
          />
          <Tooltip
            {...tooltipProps(tokens)}
            cursor={{ fill: tokens.grid, fillOpacity: 0.4 }}
            formatter={(value, _name, item) => {
              const row = item?.payload as { count: number } | undefined;
              const count = row?.count ?? Number(value);
              return [`${count} ${unit} \u00b7 ${share(count, total)}`, unit];
            }}
          />
          <Bar dataKey="count" barSize={11} isAnimationActive={false} radius={0}>
            {rows.map((row, index) => (
              <Cell key={row.label} fill={tokens.ramp[index % tokens.ramp.length]} />
            ))}
            <LabelList
              dataKey="count"
              position="right"
              formatter={(value) => `${value} \u00b7 ${share(Number(value), total)}`}
              style={{ fill: tokens.muted, fontSize: 9.5, fontFamily: "var(--font-mono)" }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/* ---------------------------------------------------------------------------
 * Prediction status: a stacked bar per model, with a real legend.
 *
 * Model outcomes (correct, incorrect) and infrastructure outcomes (timeout,
 * provider error, unparseable) are different kinds of thing, so they are
 * separated in the legend and never summed into one "failure" figure.
 * ------------------------------------------------------------------------- */
const STATUS_ORDER = [
  "correct",
  "incorrect",
  "abstained",
  "unparseable",
  "timeout",
  "provider_error",
  "unsupported",
  "skipped",
] as const;

const STATUS_LABEL: Record<string, string> = {
  correct: "Correct",
  incorrect: "Incorrect",
  abstained: "Abstained",
  unparseable: "Unparseable",
  timeout: "Timeout",
  provider_error: "Provider error",
  unsupported: "Unsupported",
  skipped: "Skipped",
};

export function StatusStack({
  models,
}: {
  models: { name: string; counts: Record<string, number>; total: number }[];
}) {
  const tokens = useChartTokens();

  const colour: Record<string, string> = {
    correct: tokens.success,
    incorrect: tokens.critical,
    abstained: tokens.warning,
    unparseable: tokens.warning,
    timeout: tokens.ramp[3],
    provider_error: tokens.ramp[4],
    unsupported: tokens.neutral,
    skipped: tokens.neutral,
  };

  const rows = models.map((model) => {
    const row: Record<string, number | string> = { name: model.name };
    for (const key of STATUS_ORDER) row[key] = model.counts[key] ?? 0;
    return row;
  });

  const present = STATUS_ORDER.filter((key) =>
    models.some((model) => (model.counts[key] ?? 0) > 0),
  );

  // The aggregate is the sum over every model-task pair, which is a different population
  // from any single model's row. Both are labelled so the two are never conflated.
  const attempts = models.reduce((sum, model) => sum + model.total, 0);
  const totals: Record<string, number> = {};
  for (const key of STATUS_ORDER) {
    totals[key] = models.reduce((sum, model) => sum + (model.counts[key] ?? 0), 0);
  }

  const chartHeight = Math.max(84, rows.length * 40 + 26);

  return (
    <>
      <ChartFrame height={chartHeight} label="Prediction status distribution">
        <ResponsiveContainer width="100%" height={chartHeight}>
          <BarChart
            data={rows}
            layout="vertical"
            margin={{ top: 2, right: 8, bottom: 2, left: 0 }}
            barCategoryGap="34%"
          >
            <XAxis type="number" {...axisProps(tokens)} />
            <YAxis
              type="category"
              dataKey="name"
              width={categoryAxisWidth(rows.map((r) => String(r.name)), 11)}
              interval={0}
              {...axisProps(tokens)}
              tick={<CategoryTick fill={tokens.text} fontSize={11} />}
            />
            <Tooltip
              {...tooltipProps(tokens)}
              formatter={(value, name, item) => {
                const row = item?.payload as { name?: string } | undefined;
                const model = models.find((m) => m.name === row?.name);
                const count = Number(value);
                const of = model ? ` of ${model.total}` : "";
                return [
                  `${count}${of} \u00b7 ${share(count, model?.total ?? attempts)}`,
                  STATUS_LABEL[String(name)] ?? String(name),
                ];
              }}
            />
            {present.map((key) => (
              <Bar
                key={key}
                dataKey={key}
                stackId="status"
                fill={colour[key]}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </ChartFrame>

      <div className="legend">
        {present.map((key) => (
          <span className="legend__item" key={key}>
            <span
              className="legend__swatch"
              style={{ background: colour[key] }}
              aria-hidden="true"
            />
            {STATUS_LABEL[key]}
            <span className="legend__value">
              {totals[key]}
              <span className="legend__of">/{attempts}</span>
            </span>
          </span>
        ))}
      </div>

      <p className="chart__caption">
        {models.length} models &times; {models[0]?.total ?? 0} tasks ={" "}
        <span className="mono">{attempts}</span> prediction attempts. The legend totals are
        aggregated across models; each bar is one model&rsquo;s own {models[0]?.total ?? 0}.
      </p>
    </>
  );
}

/* ---------------------------------------------------------------------------
 * Latency: median against p95, one mark per model.
 *
 * Two numbers per model do not justify a scatter plot with a bubble-size
 * dimension. A small table with a proportional bar is more readable and does
 * not imply a distribution the data does not contain.
 * ------------------------------------------------------------------------- */
export function LatencyBars({
  models,
}: {
  models: { name: string; median: number | null; p95: number | null; n: number }[];
}) {
  const rows = models.filter((model) => model.median !== null);
  if (rows.length === 0) {
    return <div className="chart-empty">No latency recorded.</div>;
  }
  const max = Math.max(...rows.map((model) => model.p95 ?? model.median ?? 0), 1);

  return (
    <>
      <table className="table--lead">
        <thead>
          <tr>
            <th scope="col">Model</th>
            <th scope="col" className="num">
              Median
            </th>
            <th scope="col" className="num">
              p95
            </th>
            <th scope="col" className="num">
              n
            </th>
            <th scope="col" aria-label="Relative latency" style={{ width: "30%" }} />
          </tr>
        </thead>
        <tbody>
          {rows.map((model) => (
            <tr key={model.name}>
              <td>
                <span className="mono strong">{model.name}</span>
              </td>
              <td className="num">{Math.round(model.median ?? 0).toLocaleString("en-US")} ms</td>
              <td className="num faint">
                {model.p95 === null
                  ? "\u2014"
                  : `${Math.round(model.p95).toLocaleString("en-US")} ms`}
              </td>
              <td className="num faint">{model.n}</td>
              <td>
                <span
                  aria-hidden="true"
                  style={{
                    display: "block",
                    height: 6,
                    width: `${((model.median ?? 0) / max) * 100}%`,
                    background: "var(--accent)",
                    minWidth: 2,
                  }}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="chart__caption">
        Latency is measured over every prediction attempt, including ones that produced no
        usable answer, so its n is larger than the accuracy denominator. Accuracy counts only
        scorable predictions. The two populations are different and are never pooled.
      </p>
    </>
  );
}
