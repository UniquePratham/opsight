"use client";

import { ThemeProvider } from "next-themes";
import type { ReactNode } from "react";

/**
 * Theme provider.
 *
 * `attribute="data-theme"` matches the token selectors in globals.css, and
 * `disableTransitionOnChange` stops every surface animating at once when the
 * theme flips. `enableSystem` makes "System" a real third option.
 *
 * `defaultTheme="system"` is the honest default: a visitor who has expressed no
 * preference should get the one their operating system already uses.
 */
export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider
      attribute="data-theme"
      defaultTheme="system"
      enableSystem
      disableTransitionOnChange
      storageKey="opsight-theme"
    >
      {children}
    </ThemeProvider>
  );
}
