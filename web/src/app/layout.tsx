import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "OpsSight \u2014 a visual task factory for industrial dashboards",
    template: "%s \u00b7 OpsSight",
  },
  description:
    "OpsSight generates synthetic industrial dashboards, derives visual-reasoning questions from the same structured scenario, and verifies every reference answer against the rendered screenshot.",
  applicationName: "OpsSight",
  authors: [{ name: "The Silicon OGs" }],
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  themeColor: "#0b0d10",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main">
          Skip to content
        </a>
        <header className="site-header">
          <div className="shell site-header__inner">
            <Link className="brand" href="/">
              <span className="brand__mark" aria-hidden="true" />
              <span>OpsSight</span>
              <span className="brand__sub">Visual Task Factory</span>
            </Link>
            <Nav />
          </div>
        </header>
        <main id="main" className="shell">
          {children}
        </main>
        <footer className="site-footer">
          <div className="shell site-footer__inner">
            <span>OpsSight &middot; The Silicon OGs &middot; Innodata AI Hackathon</span>
            <span>Every figure is read from the generated dataset, not written by hand.</span>
          </div>
        </footer>
      </body>
    </html>
  );
}
