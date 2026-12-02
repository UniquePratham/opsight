"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/tasks/", label: "Tasks" },
  { href: "/scenarios/", label: "Scenarios" },
  { href: "/evaluation/", label: "Evaluation" },
  { href: "/validation/", label: "Validation" },
];

export function Nav() {
  const pathname = usePathname() ?? "/";

  return (
    <nav className="nav" aria-label="Primary">
      {NAV.map((item) => {
        const active =
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href.replace(/\/$/, ""));
        return (
          <Link key={item.href} href={item.href} aria-current={active ? "page" : undefined}>
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
