"use client";

import type { ReactNode } from "react";
import { useChartReady } from "./tokens";

/**
 * Reserves the chart's final height and renders the chart only after mount.
 *
 * Recharts 3 measures its container with a ResizeObserver and draws nothing
 * during server rendering. Rendering it before hydration leaves an empty box
 * that never fills. This wrapper keeps the layout stable (the height is
 * reserved) and swaps in the chart as soon as the client is live.
 */
export function ChartFrame({
  height,
  children,
  label,
}: {
  height: number;
  children: ReactNode;
  label: string;
}) {
  const ready = useChartReady();

  return (
    <div className="chart" style={{ height }} role="group" aria-label={label}>
      {ready ? (
        children
      ) : (
        <div
          className="skeleton"
          style={{ height, width: "100%" }}
          aria-hidden="true"
        />
      )}
    </div>
  );
}
