import type { Metadata, Viewport } from "next";
import { dataset } from "@/data";
import { Header } from "@/components/Header";
import { Providers } from "@/components/Providers";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "OpsSight \u2014 a visual task factory for industrial dashboards",
    template: "%s \u00b7 OpsSight",
  },
  description:
    "OpsSight measures whether multimodal models can correctly interpret industrial dashboards through reproducible visual-reasoning tasks with independently verified answers.",
  applicationName: "OpsSight",
  authors: [{ name: "The Silicon OGs" }],
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6f7f9" },
    { media: "(prefers-color-scheme: dark)", color: "#0c0f14" },
  ],
};

/**
 * Applies the stored theme before first paint.
 *
 * next-themes writes the attribute on mount, which is one frame too late and
 * shows a flash of the wrong theme. This runs synchronously in <head>.
 */
const THEME_SCRIPT =
  "(function(){try{var k='opsight-theme';var s=localStorage.getItem(k);" +
  "var m=window.matchMedia('(prefers-color-scheme: dark)').matches;" +
  "var t=(s==='light'||s==='dark')?s:((s==='system'||!s)?(m?'dark':'light'):'dark');" +
  "document.documentElement.setAttribute('data-theme',t);}" +
  "catch(e){document.documentElement.setAttribute('data-theme','dark');}})();";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <Providers>
          <a className="skip-link" href="#main">
            Skip to content
          </a>
          <Header taskCount={dataset.summary.taskCount} />
          <main id="main" className="shell main">
            {children}
          </main>
          <footer className="footer">
            <div className="shell footer__inner">
              <span>OpsSight &middot; The Silicon OGs &middot; Innodata AI Hackathon</span>
              <span>Every figure is read from the generated dataset, not written by hand.</span>
            </div>
          </footer>
        </Providers>
      </body>
    </html>
  );
}
