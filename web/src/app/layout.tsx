import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { dataset } from "@/data";
import { Header } from "@/components/Header";
import { Providers } from "@/components/Providers";
import "./globals.css";

/**
 * Two faces, two jobs.
 *
 * Inter carries prose and headings. JetBrains Mono carries every identifier,
 * seed, resolution and number, so quantitative values align on a column and
 * technical metadata is visually distinct from reading text.
 */
const inter = Inter({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-inter",
});

const mono = JetBrains_Mono({
  subsets: ["latin"],
  display: "swap",
  weight: ["400", "500", "600"],
  variable: "--font-mono-face",
});

export const metadata: Metadata = {
  title: {
    default: "OpsSight \u2014 visual reasoning on industrial dashboards",
    template: "%s \u00b7 OpsSight",
  },
  description:
    `A benchmark of ${dataset.summary.taskCount} visual tasks over ${dataset.summary.scenarioCount} generated industrial dashboards, with independent validation and explicit audit limitations.`,
  applicationName: "OpsSight",
  authors: [{ name: "The Silicon OGs" }],
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f7f6f3" },
    { media: "(prefers-color-scheme: dark)", color: "#0e0f11" },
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
  "var mode=(s==='light'||s==='dark'||s==='system')?s:'system';" +
  "var t=mode==='system'?(m?'dark':'light'):mode;" +
  "var d=document.documentElement;" +
  "d.setAttribute('data-theme',t);d.setAttribute('data-theme-mode',mode);}" +
  "catch(e){document.documentElement.setAttribute('data-theme','dark');" +
  "document.documentElement.setAttribute('data-theme-mode','dark');}})();";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${mono.variable}`} suppressHydrationWarning>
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
              <span>
                OpsSight &middot; The Silicon OGs &middot; Innodata AI Hackathon, Visual Task
                Factory
              </span>
              <span>
                Every figure on this site is read from the generated dataset at build time.
              </span>
            </div>
          </footer>
        </Providers>
      </body>
    </html>
  );
}
