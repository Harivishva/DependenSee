import { AlertTriangle, Loader2, Inbox } from "lucide-react";
import { ReactNode, ButtonHTMLAttributes, useState } from "react";
import { ApiError } from "../services/api";

type Variant = "default" | "primary" | "danger" | "ghost" | "dark" | "darkPrimary" | "darkDanger";
const variants: Record<Variant, string> = {
  default: "border border-line bg-surface text-ink hover:bg-hover",
  primary: "border border-accent bg-accent text-white hover:bg-[#284f93]",
  danger: "border border-line bg-surface text-bad hover:bg-bad-soft",
  ghost: "border border-transparent text-muted hover:bg-hover hover:text-ink",
  dark: "border border-cv-line bg-cv-surface text-cv-ink hover:bg-[#262d36]",
  darkPrimary: "border border-[#3b7ddd] bg-[#2a5db0] text-white hover:bg-[#3369bd]",
  darkDanger: "border border-cv-line bg-cv-surface text-[#ff8a8e] hover:bg-[#2c2024]",
};

export function Button({ variant = "default", className = "", busy, children, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; busy?: boolean }) {
  return (
    <button
      {...rest}
      disabled={rest.disabled || busy}
      className={`inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-[12.5px] font-medium disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`}
    >
      {busy && <Loader2 size={13} className="animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

/** Two-step confirmation for destructive actions (no modal). */
export function ConfirmButton({ label, confirmLabel = "Confirm", onConfirm, variant = "danger", busy, className = "" }:
  { label: ReactNode; confirmLabel?: string; onConfirm: () => void; variant?: Variant; busy?: boolean; className?: string }) {
  const [armed, setArmed] = useState(false);
  if (!armed) return <Button variant={variant} className={className} onClick={() => setArmed(true)}>{label}</Button>;
  return (
    <span className="inline-flex items-center gap-1" role="group" aria-label="Confirm action">
      <Button variant={variant} busy={busy} onClick={() => { onConfirm(); setArmed(false); }}>{confirmLabel}</Button>
      <Button variant="ghost" onClick={() => setArmed(false)}>Cancel</Button>
    </span>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-[17px] font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-0.5 max-w-3xl text-[12.5px] text-muted">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Section({ title, aside, children, className = "" }: { title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`mb-6 ${className}`}>
      {(title || aside) && (
        <div className="mb-2 flex items-center justify-between border-b border-line pb-1.5">
          <h2 className="text-[12.5px] font-semibold">{title}</h2>
          {aside && <div className="text-[12px] text-muted">{aside}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Loading({ label = "Loading…", dark = false }: { label?: string; dark?: boolean }) {
  return (
    <div role="status" className={`flex items-center gap-2 py-10 text-[12.5px] ${dark ? "text-cv-muted" : "text-muted"}`}>
      <Loader2 size={15} className="animate-spin" aria-hidden /> {label}
    </div>
  );
}

export function EmptyState({ title, hint, action, dark = false }: { title: string; hint?: ReactNode; action?: ReactNode; dark?: boolean }) {
  return (
    <div className={`flex flex-col items-center gap-2 py-14 text-center ${dark ? "text-cv-muted" : "text-muted"}`}>
      <Inbox size={22} strokeWidth={1.5} aria-hidden />
      <div className={`text-[13px] font-medium ${dark ? "text-cv-ink" : "text-ink"}`}>{title}</div>
      {hint && <div className="max-w-md text-[12.5px]">{hint}</div>}
      {action}
    </div>
  );
}

export function ErrorState({ error, retry, dark = false }: { error: unknown; retry?: () => void; dark?: boolean }) {
  const e = error as ApiError;
  const offline = e instanceof ApiError && e.status === 0;
  return (
    <div role="alert" className={`flex items-start gap-2.5 rounded-md border p-3 text-[12.5px] ${dark ? "border-[#5a2a2e] bg-[#2a1b1e] text-[#ffb4b6]" : "border-[#f1c9cb] bg-bad-soft text-[#8a1f24]"}`}>
      <AlertTriangle size={15} className="mt-0.5 shrink-0" aria-hidden />
      <div className="flex-1">
        <div className="font-medium">{offline ? "Backend unavailable" : "Something went wrong"}</div>
        <div className="mt-0.5 opacity-90">{e?.message ?? "Unknown error"}</div>
        {offline && <div className="mt-1 opacity-80">Start the API with <span className="mono">python scripts/run.py</span> and reload.</div>}
      </div>
      {retry && <Button variant={dark ? "dark" : "default"} onClick={retry}>Retry</Button>}
    </div>
  );
}

export function Notice({ tone = "info", children, className = "" }: { tone?: "info" | "warn" | "bad" | "ok"; children: ReactNode; className?: string }) {
  const tones = {
    info: "border-line bg-surface text-muted",
    warn: "border-[#ecd9ae] bg-warn-soft text-[#7a5410]",
    bad: "border-[#f1c9cb] bg-bad-soft text-[#8a1f24]",
    ok: "border-[#c5e1d0] bg-ok-soft text-[#1f6a41]",
  };
  return <div className={`rounded-md border px-3 py-2 text-[12.5px] ${tones[tone]} ${className}`}>{children}</div>;
}

export function Tag({ children, tone = "neutral", title }: { children: ReactNode; tone?: "neutral" | "bad" | "warn" | "ok" | "blue"; title?: string }) {
  const tones = {
    neutral: "bg-hover text-muted",
    bad: "bg-bad-soft text-bad",
    warn: "bg-warn-soft text-warn",
    ok: "bg-ok-soft text-ok",
    blue: "bg-accent-soft text-accent",
  };
  return <span title={title} className={`inline-flex items-center rounded px-1.5 py-px text-[11px] font-medium ${tones[tone]}`}>{children}</span>;
}

/** Inline definition-list stat: label above, tabular number below. No card chrome. */
export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: string; tone?: "bad" | "warn" | "ok" }) {
  const color = tone === "bad" ? "text-bad" : tone === "warn" ? "text-warn" : tone === "ok" ? "text-ok" : "text-ink";
  return (
    <div className="min-w-[96px]" title={hint}>
      <dt className="text-[11.5px] text-muted">{label}</dt>
      <dd className={`num text-[19px] font-semibold leading-tight ${color}`}>{value}</dd>
    </div>
  );
}

export function Mono({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <span className={`mono ${className}`}>{children}</span>;
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="flex flex-col gap-1 text-[12px] text-muted">
      <span>{label}</span>
      {children}
      {hint && <span className="text-[11.5px]">{hint}</span>}
    </label>
  );
}

export const inputCls = "h-7 rounded-md border border-line bg-surface px-2 text-[12.5px] text-ink placeholder:text-muted";
export const darkInputCls = "h-7 rounded-md border border-cv-line bg-cv-bg px-2 text-[12.5px] text-cv-ink placeholder:text-cv-muted";
