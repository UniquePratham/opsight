"use client";

import { Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

const MODES = [
  { value: "light", label: "Light", Icon: Sun },
  { value: "dark", label: "Dark", Icon: Moon },
  { value: "system", label: "System", Icon: Monitor },
] as const;

/**
 * Three explicit modes as a segmented control.
 *
 * A cycling button hides two of the three states behind repeated clicks and
 * gives no indication of which mode is active. A segmented control shows all
 * three at once, so "system" is discoverable rather than accidental.
 *
 * Before mount the pressed state is read from the attribute the inline script
 * already wrote, so the control is never blank on first paint.
 */
export function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => setMounted(true), []);

  const stored =
    typeof document !== "undefined"
      ? document.documentElement.getAttribute("data-theme-mode")
      : null;
  const current = mounted ? (theme ?? "system") : (stored ?? "system");

  return (
    <div className="theme-select" role="group" aria-label="Colour theme">
      {MODES.map(({ value, label, Icon }) => (
        <button
          key={value}
          type="button"
          className="theme-select__option"
          onClick={() => setTheme(value)}
          aria-pressed={current === value}
          aria-label={`${label} theme`}
          title={`${label} theme`}
        >
          <Icon size={14} strokeWidth={1.75} aria-hidden="true" />
        </button>
      ))}
    </div>
  );
}
