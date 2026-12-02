"use client";

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { useReducedMotion } from "framer-motion";

/**
 * Reads the design tokens from the live document so charts use exactly the same
 * colours as the rest of the page, in whichever theme is active.
 *
 * Recharts needs concrete colour strings, not CSS variables, so the tokens are
 * resolved once per theme change rather than duplicated in a second palette.
 */
export type ChartTokens = {
  grid: string;
  axis: string;
  text: string;
  muted: string;
  surface: string;
  border: string;
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  series: string[];
  success: string;
  warning: string;
  critical: string;
  info: string;
  neutral: string;
  accent: string;
};

const FALLBACK: ChartTokens = {
  grid: "#232b36",
  axis: "#3d4757",
  text: "#e7ecf3",
  muted: "#7d8896",
  surface: "#141920",
  border: "#242c37",
  tooltipBg: "#191f28",
  tooltipBorder: "#35404e",
  tooltipText: "#e7ecf3",
  series: ["#5b9dff", "#4ac26b", "#d9a441", "#f0736a", "#a78bfa", "#3fc9c1"],
  success: "#4ac26b",
  warning: "#d9a441",
  critical: "#f0736a",
  info: "#6cb0ff",
  neutral: "#7d8896",
  accent: "#5b9dff",
};

function readTokens(): ChartTokens {
  if (typeof window === "undefined") return FALLBACK;
  const style = getComputedStyle(document.documentElement);
  const get = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback;
  return {
    grid: get("--chart-grid", FALLBACK.grid),
    axis: get("--chart-axis", FALLBACK.axis),
    text: get("--text", FALLBACK.text),
    muted: get("--text-muted", FALLBACK.muted),
    surface: get("--surface", FALLBACK.surface),
    border: get("--border", FALLBACK.border),
    tooltipBg: get("--tooltip-bg", FALLBACK.tooltipBg),
    tooltipBorder: get("--tooltip-border", FALLBACK.tooltipBorder),
    tooltipText: get("--tooltip-text", FALLBACK.tooltipText),
    series: [
      get("--chart-1", FALLBACK.series[0]),
      get("--chart-2", FALLBACK.series[1]),
      get("--chart-3", FALLBACK.series[2]),
      get("--chart-4", FALLBACK.series[3]),
      get("--chart-5", FALLBACK.series[4]),
      get("--chart-6", FALLBACK.series[5]),
    ],
    success: get("--success", FALLBACK.success),
    warning: get("--warning", FALLBACK.warning),
    critical: get("--critical", FALLBACK.critical),
    info: get("--info", FALLBACK.info),
    neutral: get("--neutral", FALLBACK.neutral),
    accent: get("--accent", FALLBACK.accent),
  };
}

export function useChartTokens(): ChartTokens {
  const { resolvedTheme } = useTheme();
  const [tokens, setTokens] = useState<ChartTokens>(FALLBACK);

  useEffect(() => {
    // One frame after the attribute flips, so the computed values are current.
    const id = requestAnimationFrame(() => setTokens(readTokens()));
    return () => cancelAnimationFrame(id);
  }, [resolvedTheme]);

  return tokens;
}

/**
 * Whether the chart may animate.
 *
 * Charts render on the server with `isAnimationActive={false}` so the first paint
 * already contains the geometry. Animation is enabled only after mount, which
 * means a slow or failed hydration leaves a fully drawn chart rather than an
 * empty one.
 */
export function useChartAnimation(): boolean {
  const reduced = useReducedMotion();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return mounted && !reduced;
}

/**
 * Whether the chart may render at all.
 *
 * Recharts 3 measures its container with a ResizeObserver and draws nothing
 * during server rendering, so a chart mounted before hydration stays empty. The
 * wrapper reserves the final height and shows a quiet placeholder until mount,
 * which keeps the layout stable and avoids a zero-height flash.
 */
export function useChartReady(): boolean {
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);
  return ready;
}

/** Shared axis styling so every chart reads the same. */
export function axisProps(tokens: ChartTokens) {
  return {
    stroke: tokens.axis,
    tick: { fill: tokens.muted, fontSize: 10.5 },
    tickLine: false,
    axisLine: { stroke: tokens.axis },
  } as const;
}

export function tooltipProps(tokens: ChartTokens) {
  return {
    contentStyle: {
      background: tokens.tooltipBg,
      border: `1px solid ${tokens.tooltipBorder}`,
      borderRadius: 5,
      fontSize: 11.5,
      color: tokens.tooltipText,
      padding: "7px 9px",
      boxShadow: "0 2px 8px rgba(0,0,0,0.18)",
    },
    labelStyle: { color: tokens.tooltipText, fontWeight: 600, marginBottom: 3 },
    itemStyle: { color: tokens.tooltipText },
    cursor: { fill: tokens.grid, fillOpacity: 0.35 },
  } as const;
}
