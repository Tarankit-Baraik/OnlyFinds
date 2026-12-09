// Shared presentational pieces. No state here; pages and components.tsx own behaviour.
import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

const ICONS = {
  heart: "M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z",
  thumbsDown:
    "M17 14V2M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z",
  eyeOff:
    "M9.88 9.88a3 3 0 1 0 4.24 4.24M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68M6.61 6.61A13.53 13.53 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61M2 2l20 20",
  info: "M12 16v-4M12 8h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z",
  x: "M18 6 6 18M6 6l12 12",
  sun: "M12 3v2M12 19v2M5.64 5.64l1.41 1.41M16.95 16.95l1.41 1.41M3 12h2M19 12h2M5.64 18.36l1.41-1.41M16.95 7.05l1.41-1.41M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z",
  moon: "M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z",
  search: "m21 21-4.34-4.34M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z",
  arrowRight: "M5 12h14M12 5l7 7-7 7",
  refresh: "M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8M21 3v5h-5M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16M8 16H3v5",
  menu: "M4 6h16M4 12h16M4 18h16",
  alert: "M12 9v4M12 17h.01M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z",
  sparkle: "M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M5.6 18.4l2.8-2.8M15.6 8.4l2.8-2.8",
  chevronDown: "m6 9 6 6 6-6",
  check: "M20 6 9 17l-5-5",
} as const;
export type IconName = keyof typeof ICONS;

// The open-box mark, traced from the supplied logo photo; app/icon.svg draws the same path
export function Logo({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="-9 32 560 560" fill="none" stroke="currentColor" strokeWidth={30} strokeLinecap="round"
      strokeLinejoin="round" className={className} aria-hidden="true">
      <path d="M100 238 15 185l175-65 82 55 80-55 175 65-87 53M100 238l172-63 168 63-168 67ZM100 238l-85 57 175 60 82-50 80 50 175-60-87-57M100 325v110l172 70 168-70V325M272 305v200" />
    </svg>
  );
}

export function Icon({ name, className = "size-4" }: { name: IconName; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round"
      strokeLinejoin="round" className={className} aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}

const BTN = {
  primary: "bg-ink text-bg hover:opacity-90",
  accent: "bg-accent text-accent-ink hover:opacity-90",
  outline: "border border-line bg-surface text-ink hover:border-ink/40",
  ghost: "text-muted hover:text-ink hover:bg-tile",
} as const;

export function Button({ variant = "outline", size = "md", className = "", ...rest }: ComponentProps<"button"> & {
  variant?: keyof typeof BTN;
  size?: "sm" | "md";
}) {
  const s = size === "sm" ? "h-8 px-3 text-xs" : "h-10 px-5 text-sm";
  return (
    <button type="button" {...rest}
      className={`inline-flex items-center justify-center gap-2 rounded-full font-medium transition disabled:cursor-not-allowed disabled:opacity-45 ${s} ${BTN[variant]} ${className}`} />
  );
}

export function ButtonLink({ href, variant = "outline", children, className = "" }: {
  href: string;
  variant?: keyof typeof BTN;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Link href={href} className={`inline-flex h-10 items-center justify-center gap-2 rounded-full px-5 text-sm font-medium transition ${BTN[variant]} ${className}`}>
      {children}
    </Link>
  );
}

export function Badge({ children, tone = "neutral", className = "" }: {
  children: ReactNode;
  tone?: "neutral" | "accent" | "ok" | "warn" | "bad";
  className?: string;
}) {
  const t = {
    neutral: "border-line text-muted",
    accent: "border-transparent bg-accent-soft text-accent",
    ok: "border-ok/30 text-ok",
    warn: "border-warn/30 text-warn",
    bad: "border-bad/30 text-bad",
  }[tone];
  return <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${t} ${className}`}>{children}</span>;
}

export function Dot({ tone }: { tone: "ok" | "warn" | "bad" | "neutral" }) {
  const c = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad", neutral: "bg-faint" }[tone];
  return <span className={`inline-block size-2 shrink-0 rounded-full ${c}`} aria-hidden="true" />;
}

export function Eyebrow({ children, as: Tag = "p" }: { children: ReactNode; as?: "p" | "h2" }) {
  return <Tag className="text-xs font-medium uppercase tracking-[0.14em] text-muted">{children}</Tag>;
}

export function PageHeader({ eyebrow, title, children, aside, wide = false }: {
  eyebrow?: string;
  title: ReactNode;
  children?: ReactNode;
  aside?: ReactNode;
  wide?: boolean; // text runs the full width
}) {
  return (
    <header className="flex flex-col gap-6 pb-10 md:flex-row md:items-end md:justify-between">
      <div className={`space-y-4 ${wide ? "" : "max-w-2xl"}`}>
        {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
        <h1 className="font-serif text-5xl leading-[1.05] tracking-tight md:text-6xl">{title}</h1>
        {children && <div className="text-base leading-relaxed text-muted">{children}</div>}
      </div>
      {aside}
    </header>
  );
}

export function SectionTitle({ title, children, id }: { title: string; children?: ReactNode; id?: string }) {
  return (
    <div className="mb-6 max-w-3xl space-y-2" id={id}>
      <h2 className="font-serif text-3xl tracking-tight">{title}</h2>
      {children && <div className="text-sm leading-relaxed text-muted">{children}</div>}
    </div>
  );
}

export function Container({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`wrap ${className}`}>{children}</div>;
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-line bg-surface ${className}`}>{children}</div>;
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-xl bg-tile ${className}`} aria-hidden="true" />;
}

export function Stat({ label, value, note, hint }: { label: string; value: ReactNode; note?: ReactNode; hint?: string }) {
  return (
    <div className="space-y-2" title={hint}>
      <p className="text-xs font-medium text-muted">{label}</p>
      <p className="text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
      {note && <p className="text-xs leading-relaxed text-muted">{note}</p>}
    </div>
  );
}

export function Notice({ tone = "neutral", title, children, action }: {
  tone?: "neutral" | "warn" | "bad" | "accent";
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  const t = { neutral: "border-line bg-surface", warn: "border-warn/30 bg-warn/5", bad: "border-bad/30 bg-bad/5", accent: "border-accent/25 bg-accent-soft/60" }[tone];
  return (
    <div role={tone === "bad" ? "alert" : undefined} className={`flex flex-col gap-3 rounded-2xl border p-5 sm:flex-row sm:items-start sm:justify-between ${t}`}>
      <div className="flex gap-3">
        <span className={tone === "bad" ? "text-bad" : tone === "warn" ? "text-warn" : "text-accent"}>
          <Icon name={tone === "bad" || tone === "warn" ? "alert" : "info"} className="mt-0.5 size-4" />
        </span>
        <div className="space-y-1">
          <p className="text-sm font-medium">{title}</p>
          {children && <div className="text-sm leading-relaxed text-muted">{children}</div>}
        </div>
      </div>
      {action && <div className="shrink-0 sm:pl-4">{action}</div>}
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-2xl border border-dashed border-line px-6 py-16 text-center">
      <p className="font-serif text-2xl">{title}</p>
      {children && <div className="max-w-md text-sm text-muted">{children}</div>}
      {action}
    </div>
  );
}

export function Segmented<T extends string>({ value, options, onChange, label, size = "md" }: {
  value: T;
  options: readonly (readonly [T, string])[];
  onChange: (v: T) => void;
  label: string;
  size?: "md" | "lg";
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-full border border-line bg-surface p-1"
      onKeyDown={(e) => {
        // radio group pattern: one Tab stop, arrow keys move the choice
        const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
        if (!step) return;
        e.preventDefault();
        const i = (options.findIndex(([v]) => v === value) + step + options.length) % options.length;
        onChange(options[i][0]);
        (e.currentTarget.children[i] as HTMLElement).focus();
      }}>
      {options.map(([v, text]) => (
        <button key={v} type="button" role="radio" aria-checked={v === value} tabIndex={v === value ? 0 : -1} onClick={() => onChange(v)}
          className={`rounded-full font-medium transition ${size === "lg" ? "px-6 py-2.5 text-sm" : "px-4 py-1.5 text-xs"} ${v === value ? "bg-ink text-bg" : "text-muted hover:text-ink"}`}>
          {text}
        </button>
      ))}
    </div>
  );
}

export const fmt = (v: number | null | undefined, digits = 4) => (v == null ? "n/a" : v.toFixed(digits));
export const fmtInt = (v: number) => v.toLocaleString("en-US");
