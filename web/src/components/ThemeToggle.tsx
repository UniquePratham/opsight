"use client";

import { Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

const ORDER = ["light", "dark", "system"] as const;
type Mode = (typeof ORDER)[number];

const LABEL: Record<Mode, string> = {
  light: "Light",
  dark: "Dark",
  system: "System",
};

/**
 * Cycles light → dark → system.
 *
 * The icon is rendered from the first paint using the theme the inline script
 * already applied to <html>, so the control is never an empty box. Only the
 * click handler waits for mount, because it needs the provider.
 */
export function ThemeToggle() {
  const { theme, setTheme, resolvedTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => setMounted(true), []);

  // Before mount, read the attribute the inline script set.
  const initial =
    typeof document !== "undefined"
      ? (document.documentElement.getAttribute("data-theme") as Mode | null)
      : null;
  const current = (mounted ? (theme as Mode | undefined) : initial) ?? "dark";
  const next = ORDER[(ORDER.indexOf(current) + 1) % ORDER.length];
  const Icon = current === "light" ? Sun : current === "dark" ? Moon : Monitor;

  return (
    <button
      className="theme-toggle"
      type="button"
      onClick={() => setTheme(next)}
      aria-label={`Theme: ${LABEL[current]}. Switch to ${LABEL[next]}.`}
      title={`Theme: ${LABEL[current]} \u2014 click for ${LABEL[next]}`}
    >
      <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
      <span className="sr-only">
        {LABEL[current]}
        {current === "system" && resolvedTheme ? ` (${resolvedTheme})` : ""}
      </span>
    </button>
  );
}
