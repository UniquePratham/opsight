"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { ThemeToggle } from "./ThemeToggle";

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/studio/", label: "Studio" },
  { href: "/tasks/", label: "Tasks" },
  { href: "/scenarios/", label: "Scenarios" },
  { href: "/evaluation/", label: "Evaluation" },
  { href: "/validation/", label: "Validation" },
  { href: "/reports/", label: "Reports" },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname.startsWith(href.replace(/\/$/, ""));
}

export function Header({ taskCount }: { taskCount: number }) {
  const pathname = usePathname() ?? "/";
  const [open, setOpen] = useState(false);

  // Close the drawer on navigation.
  useEffect(() => setOpen(false), [pathname]);

  // Escape closes the drawer.
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <>
      <header className="header">
        <div className="shell header__inner">
          <Link className="brand" href="/" aria-label="OpsSight home">
            <span className="brand__mark" aria-hidden="true">
              {/* Viewfinder brackets around an aperture: the product reads a rendered
                  dashboard and checks what is actually visible inside the frame. */}
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path
                  d="M2 6.5V3.5A1.5 1.5 0 0 1 3.5 2h3M13.5 2h3A1.5 1.5 0 0 1 18 3.5v3M18 13.5v3a1.5 1.5 0 0 1-1.5 1.5h-3M6.5 18h-3A1.5 1.5 0 0 1 2 16.5v-3"
                  stroke="currentColor"
                  strokeWidth="1.6"
                  strokeLinecap="square"
                />
                <circle cx="10" cy="10" r="3.1" stroke="currentColor" strokeWidth="1.6" />
                <circle cx="10" cy="10" r="1.05" fill="currentColor" />
              </svg>
            </span>
            <span className="brand__name">OpsSight</span>
            <span className="brand__tag">Visual Task Factory</span>
          </Link>

          <nav className="nav" aria-label="Primary">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="nav__link"
                aria-current={isActive(pathname, item.href) ? "page" : undefined}
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="header__actions">
            <span
              className="faint mono"
              style={{ fontSize: 10.5 }}
              title="Tasks in the dataset"
            >
              {taskCount} tasks
            </span>
            <ThemeToggle />
            <button
              className="menu-button"
              type="button"
              onClick={() => setOpen((value) => !value)}
              aria-expanded={open}
              aria-controls="mobile-nav"
              aria-label={open ? "Close menu" : "Open menu"}
            >
              {open ? (
                <X size={17} strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Menu size={17} strokeWidth={1.75} aria-hidden="true" />
              )}
            </button>
          </div>
        </div>
      </header>

      {open ? (
        <nav className="mobile-nav" id="mobile-nav" aria-label="Primary mobile">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="mobile-nav__link"
              aria-current={isActive(pathname, item.href) ? "page" : undefined}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      ) : null}
    </>
  );
}
