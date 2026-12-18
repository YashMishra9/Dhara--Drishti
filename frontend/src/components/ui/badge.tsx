import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import type { StageStatus } from "@/lib/data/types";

const STATUS_DOT: Record<StageStatus, string> = {
  Completed: "bg-accent",
  Running: "bg-accent",
  Pending: "bg-muted",
  Blocked: "bg-danger",
  Failed: "bg-danger",
  "Not Yet Validated": "bg-amber",
};

const STATUS_TEXT: Record<StageStatus, string> = {
  Completed: "text-accent",
  Running: "text-accent",
  Pending: "text-muted",
  Blocked: "text-danger",
  Failed: "text-danger",
  "Not Yet Validated": "text-amber",
};

export function StatusIndicator({
  status,
  className,
}: {
  status: StageStatus;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 text-xs font-medium",
        STATUS_TEXT[status],
        className,
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", STATUS_DOT[status])} />
      <span>{status}</span>
    </span>
  );
}

export function Eyebrow({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "text-[11px] font-semibold uppercase tracking-[0.18em] text-accent",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function SectionHeader({
  eyebrow,
  title,
  subtitle,
  action,
  className,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-end justify-between gap-4 border-b border-ink/[0.08] pb-4",
        className,
      )}
    >
      <div className="min-w-0">
        {eyebrow && <Eyebrow className="mb-1.5">{eyebrow}</Eyebrow>}
        <h2 className="font-display text-lg font-bold uppercase tracking-tight text-ink sm:text-xl">
          {title}
        </h2>
        {subtitle && (
          <p className="mt-1.5 max-w-2xl text-sm text-muted">{subtitle}</p>
        )}
      </div>
      {action && <div className="flex items-center gap-2">{action}</div>}
    </div>
  );
}

export function SubtleNote({
  tone = "neutral",
  children,
  className,
}: {
  tone?: "neutral" | "warning";
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-xl border px-4 py-3 text-xs leading-relaxed",
        tone === "warning"
          ? "border-accent/25 bg-raised/70 text-amber"
          : "border-ink/[0.08] bg-panel text-soft",
        className,
      )}
    >
      {children}
    </div>
  );
}
