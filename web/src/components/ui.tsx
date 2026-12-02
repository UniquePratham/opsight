import type { Rate } from "@/data";
import { formatInterval, formatPercent } from "@/data";

export function Stat({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div className="stat">
      <span className="stat__label">{label}</span>
      <span className="stat__value">{value}</span>
      {note ? <span className="stat__note">{note}</span> : null}
    </div>
  );
}

export function StatStrip({ children }: { children: React.ReactNode }) {
  return <div className="stats">{children}</div>;
}

export function Panel({
  title,
  aside,
  children,
  className,
}: {
  title: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel${className ? ` ${className}` : ""}`}>
      <div className="panel__head">
        <h2 className="panel__title">{title}</h2>
        {aside}
      </div>
      <div className="panel__body">{children}</div>
    </section>
  );
}

export function Section({
  title,
  aside,
  children,
  id,
}: {
  title: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
  id?: string;
}) {
  return (
    <section className="section" id={id}>
      <div className="section__head">
        <h2>{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

/**
 * A rate with its sample size and Wilson interval.
 *
 * The interval is always shown, because a point estimate without one invites a
 * claim the sample cannot support.
 */
export function RateCell({ rate }: { rate: Rate }) {
  if (!rate || rate.n === 0) {
    return <span className="dim">no data</span>;
  }
  return (
    <span>
      <span className="num">{formatPercent(rate.value)}</span>
      <span className="dim" style={{ marginLeft: 8, fontSize: 11 }}>
        {formatInterval(rate)} &middot; n={rate.n}
      </span>
    </span>
  );
}

export function BarRow({
  label,
  value,
  suffix,
}: {
  label: string;
  value: number;
  suffix?: string;
}) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div className="bar-row">
      <span className="bar-row__label" title={label}>
        {label}
      </span>
      <span
        className="bar-row__track"
        role="img"
        aria-label={`${label}: ${pct.toFixed(0)} percent`}
      >
        <span className="bar-row__fill" style={{ width: `${pct}%` }} />
      </span>
      <span className="bar-row__value">{suffix ?? `${pct.toFixed(0)}%`}</span>
    </div>
  );
}

export function Badge({
  tone = "neutral",
  children,
}: {
  tone?: "ok" | "warn" | "bad" | "neutral";
  children: React.ReactNode;
}) {
  return <span className={`badge badge--${tone}`}>{children}</span>;
}

export function difficultyTone(difficulty: string): "ok" | "warn" | "bad" | "neutral" {
  if (difficulty === "easy") return "ok";
  if (difficulty === "medium") return "warn";
  if (difficulty === "hard") return "bad";
  return "neutral";
}
