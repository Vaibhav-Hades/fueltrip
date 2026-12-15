"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost"; busy?: boolean };
export function Button({ variant = "primary", busy, className, children, disabled, ...rest }: BtnProps) {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-2xl font-semibold transition active:translate-y-px disabled:opacity-60 disabled:cursor-not-allowed min-h-12 px-5";
  const styles = {
    primary: "bg-saffron-500 text-navy-950 shadow-[0_6px_20px_rgb(255_122_26/0.35)] hover:bg-saffron-400",
    secondary: "bg-white text-navy-900 border border-line hover:bg-navy-100",
    ghost: "text-navy-700 hover:bg-navy-100 min-h-10 px-3",
  }[variant];
  return (
    <button className={cx(base, styles, className)} disabled={disabled || busy} aria-busy={busy || undefined} {...rest}>
      {busy && <Spinner className="h-5 w-5" />}
      {children}
    </button>
  );
}

export function Card({ children, className, ...rest }: { children: ReactNode; className?: string } & React.HTMLAttributes<HTMLElement>) {
  return (
    <section className={cx("rounded-[1.25rem] bg-card p-4 shadow-[var(--shadow-card)] sm:p-5", className)} {...rest}>
      {children}
    </section>
  );
}

export function Spinner({ className }: { className?: string }) {
  return (
    <svg className={cx("animate-spin", className)} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function Notice({ tone = "info", title, children, action }: {
  tone?: "info" | "warn" | "error" | "ok"; title?: ReactNode; children?: ReactNode; action?: ReactNode;
}) {
  const styles = {
    info: "bg-navy-100 text-navy-900 border-navy-500/20",
    warn: "bg-warn-100 text-warn-700 border-warn-700/20",
    error: "bg-danger-100 text-danger-700 border-danger-700/20",
    ok: "bg-ok-100 text-ok-600 border-ok-600/20",
  }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cx("rounded-2xl border px-4 py-3 text-sm", styles)}>
      {title && <p className="font-semibold">{title}</p>}
      {children && <div className={title ? "mt-1" : ""}>{children}</div>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "test" | "ok" | "warn" }) {
  const s = {
    neutral: "bg-navy-100 text-navy-800",
    test: "bg-danger-100 text-danger-700 border border-danger-700/30",
    ok: "bg-ok-100 text-ok-600",
    warn: "bg-warn-100 text-warn-700",
  }[tone];
  return <span className={cx("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold", s)}>{children}</span>;
}

export function Segmented<T extends string | number>({ label, value, options, onChange, name }: {
  label: string; name: string; value: T; options: { value: T; label: ReactNode; icon?: ReactNode }[]; onChange: (v: T) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-semibold text-muted">{label}</legend>
      <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }} role="radiogroup">
        {options.map((o) => {
          const active = o.value === value;
          return (
            <label key={String(o.value)}
              className={cx("flex min-h-12 cursor-pointer flex-col items-center justify-center gap-1 rounded-2xl border px-2 py-2 text-sm font-semibold transition",
                active ? "border-navy-700 bg-navy-900 text-white shadow" : "border-line bg-white text-navy-900 hover:bg-navy-100")}>
              <input type="radio" className="sr-only" name={name} checked={active} onChange={() => onChange(o.value)} />
              {o.icon}
              <span>{o.label}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export function FieldLabel({ htmlFor, children, hint }: { htmlFor: string; children: ReactNode; hint?: ReactNode }) {
  return (
    <div className="mb-1.5">
      <label htmlFor={htmlFor} className="text-sm font-semibold text-muted">{children}</label>
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  );
}

export const inputClass =
  "w-full min-h-12 rounded-2xl border border-line bg-white px-4 text-base text-ink placeholder:text-muted/70 focus:border-navy-500 focus:outline-none focus:ring-4 focus:ring-navy-500/15";
