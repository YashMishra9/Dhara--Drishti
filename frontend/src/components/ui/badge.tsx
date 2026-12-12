import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import type { StageStatus } from "@/lib/data/types";

const STATUS_DOT: Record<StageStatus, string> = {
  Completed: "bg-[#6ed491]",
  Running: "bg-[#f5c527]",
  Pending: "bg-[#7e8078]",
  Blocked: "bg-[#e25b4b]",
  Failed: "bg-[#e25b4b]",
  "Not Yet Validated": "bg-[#d4b25f]",
};

const STATUS_TEXT: Record<StageStatus, string> = {
  Completed: "text-[#6ed491]",
  Running: "text-[#f5c527]",
  Pending: "text-[#9a9c93]",
  Blocked: "text-[#e25b4b]",
  Failed: "text-[#e25b4b]",
  "Not Yet Validated": "text-[#d4b25f]",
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
        className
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
        "text-[11px] font-semibold uppercase tracking-[0.18em] text-[#f5c527]",
        className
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
        "flex flex-wrap items-end justify-between gap-4 border-b border-white/[0.08] pb-4",
        className
      )}
    >
      <div className="min-w-0">
        {eyebrow && <Eyebrow className="mb-1.5">{eyebrow}</Eyebrow>}
        <h2 className="font-display text-lg font-bold uppercase tracking-tight text-[#f6f6f2] sm:text-xl">
          {title}
        </h2>
        {subtitle && <p className="mt-1.5 max-w-2xl text-sm text-[#9a9c93]">{subtitle}</p>}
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
        "rounded-2xl border px-4 py-3 text-xs leading-relaxed",
        tone === "warning"
          ? "border-[#f5c527]/25 bg-[#292312]/70 text-[#efe3b6]"
          : "border-white/[0.08] bg-[#1a1b18] text-[#b7b9b2]",
        className
      )}
    >
      {children}
    </div>
  );
}
