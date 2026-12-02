"use client";

import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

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
  faint: string;
  surface: string;
  border: string;
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  ramp: string[];
  success: string;
  warning: string;
  critical: string;
  info: string;
  neutral: string;
  accent: string;
};

const FALLBACK: ChartTokens = {
  grid: "#23262b",
  axis: "#3d424a",
  text: "#e8e8e4",
  muted: "#7c7c76",
  faint: "#5a5a55",
  surface: "#16181b",
  border: "#26292e",
  tooltipBg: "#1b1e22",
  tooltipBorder: "#3a3f46",
  tooltipText: "#e8e8e4",
  ramp: ["#7aa7e8", "#6a95d4", "#5a83c0", "#4a71ac", "#3a5f98", "#2a4d84"],
  success: "#4ac26b",
  warning: "#d9a441",
  critical: "#f0736a",
  info: "#7aa7e8",
  neutral: "#7c7c76",
  accent: "#7aa7e8",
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
    faint: get("--text-faint", FALLBACK.faint),
    surface: get("--surface", FALLBACK.surface),
    border: get("--border", FALLBACK.border),
    tooltipBg: get("--tooltip-bg", FALLBACK.tooltipBg),
    tooltipBorder: get("--tooltip-border", FALLBACK.tooltipBorder),
    tooltipText: get("--tooltip-text", FALLBACK.tooltipText),
    ramp: [
      get("--ramp-1", FALLBACK.ramp[0]),
      get("--ramp-2", FALLBACK.ramp[1]),
      get("--ramp-3", FALLBACK.ramp[2]),
      get("--ramp-4", FALLBACK.ramp[3]),
      get("--ramp-5", FALLBACK.ramp[4]),
      get("--ramp-6", FALLBACK.ramp[5]),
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

/**
 * Shared axis styling so every chart reads the same.
 *
 * `unit` is deliberately absent: Recharts appends it to every tick *and* to the
 * value a `tickFormatter` returns, which is how the previous build rendered
 * "0%%". The formatter is the single place a unit is applied.
 */
export function axisProps(tokens: ChartTokens) {
  return {
    stroke: tokens.axis,
    tick: { fill: tokens.muted, fontSize: 10, fontFamily: "var(--font-mono)" },
    tickLine: false,
    axisLine: { stroke: tokens.axis },
  } as const;
}

export function tooltipProps(tokens: ChartTokens) {
  return {
    contentStyle: {
      background: tokens.tooltipBg,
      border: `1px solid ${tokens.tooltipBorder}`,
      borderRadius: 2,
      fontSize: 11,
      color: tokens.tooltipText,
      padding: "6px 8px",
      boxShadow: "0 2px 8px rgba(0,0,0,0.16)",
    },
    labelStyle: {
      color: tokens.tooltipText,
      fontWeight: 600,
      marginBottom: 3,
      fontSize: 11,
    },
    itemStyle: { color: tokens.tooltipText, fontSize: 11 },
    cursor: { fill: tokens.grid, fillOpacity: 0.4 },
  } as const;
}
