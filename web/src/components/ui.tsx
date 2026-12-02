import type { ReactNode } from "react";
import type { Rate } from "@/data";
import { formatInterval, formatPercent } from "@/data";

/**
 * A strip of inline statistics on one baseline.
 *
 * This replaces the row of identical metric cards. A number with a label and a
 * note is a reading, not a container: it needs a rule above and below and a
 * shared baseline, not a border, a radius, a background and a shadow.
 */
export function Strip({ children }: { children: ReactNode }) {
  return <div className="strip">{children}</div>;
}

export function Stat({
  label,
  value,
  note,
  small,
}: {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  small?: boolean;
}) {
  return (
    <div className="strip__item">
      <span className="strip__label">{label}</span>
      <span className={`strip__value${small ? " strip__value--sm" : ""}`}>{value}</span>
      {note ? <span className="strip__note">{note}</span> : null}
    </div>
  );
}

/**
 * A bordered analytical surface.
 *
 * Used only where the content is genuinely one unit — a chart with its caption,
 * a table with its legend. A section of prose does not get one.
 */
export function Panel({
  title,
  aside,
  children,
  footer,
  flush,
  className,
}: {
  title?: string;
  aside?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  flush?: boolean;
  className?: string;
}) {
  return (
    <section className={`panel${className ? ` ${className}` : ""}`}>
      {title ? (
        <div className="panel__head">
          <h3 className="panel__title">{title}</h3>
          {aside ? <span className="panel__aside">{aside}</span> : null}
        </div>
      ) : null}
      <div className={`panel__body${flush ? " panel__body--flush" : ""}`}>{children}</div>
      {footer ? <div className="panel__foot">{footer}</div> : null}
    </section>
  );
}

/**
 * A numbered section: a rule, an index, a heading and open content.
 *
 * The index is what makes the page read as a report rather than a stack of
 * blocks — a reader can refer to "section 3" and the order is explicit.
 */
export function Section({
  title,
  index,
  note,
  lede,
  children,
  id,
}: {
  title: string;
  index?: string;
  note?: ReactNode;
  lede?: ReactNode;
  children: ReactNode;
  id?: string;
}) {
  return (
    <section className="section" id={id}>
      <div className="section__head">
        {index ? <span className="section__index">{index}</span> : null}
        <h2>{title}</h2>
        {note ? <span className="section__note">{note}</span> : null}
      </div>
      {lede ? <p className="section__lede">{lede}</p> : null}
      {children}
    </section>
  );
}

export function PageHead({
  eyebrow,
  title,
  lede,
  aside,
}: {
  eyebrow: string;
  title: string;
  lede: string;
  aside?: ReactNode;
}) {
  return (
    <header className="page-head">
      <div className="page-head__text">
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="page-head__lede">{lede}</p>
      </div>
      {aside}
    </header>
  );
}

type Tone = "success" | "warning" | "critical" | "info" | "neutral";

export function Badge({
  tone = "neutral",
  children,
  dot,
}: {
  tone?: Tone;
  children: ReactNode;
  dot?: boolean;
}) {
  return (
    <span className={`badge badge--${tone}`}>
      {dot ? <span className="badge__dot" aria-hidden="true" /> : null}
      {children}
    </span>
  );
}

export function difficultyTone(difficulty: string): Tone {
  if (difficulty === "easy") return "success";
  if (difficulty === "medium") return "warning";
  if (difficulty === "hard") return "critical";
  return "neutral";
}

/**
 * A rate with its interval and sample size.
 *
 * The interval is always shown: a point estimate without one invites a claim the
 * sample cannot support.
 */
export function RateValue({ rate, compact }: { rate: Rate; compact?: boolean }) {
  if (!rate || rate.n === 0) {
    return <span className="faint">no data</span>;
  }
  return (
    <span>
      <span className="num strong">{formatPercent(rate.value)}</span>
      {compact ? null : (
        <span className="faint" style={{ marginLeft: 6, fontSize: 10.5 }}>
          {formatInterval(rate)} &middot; n={rate.n}
        </span>
      )}
    </span>
  );
}

export function Empty({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      <span className="empty__title">{title}</span>
      {children ? <span>{children}</span> : null}
      {action}
    </div>
  );
}
