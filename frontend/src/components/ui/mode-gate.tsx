"use client";

import type { ReactNode } from "react";
import { useReadingMode, type ReadingMode } from "@/lib/mode-context";

export function ModeOnly({
  mode,
  children,
}: {
  mode: ReadingMode;
  children: ReactNode;
}) {
  const { mode: active } = useReadingMode();
  return active === mode ? <>{children}</> : null;
}

export function ModeIndicatorNote() {
  const { mode, setMode } = useReadingMode();
  return (
    <div className="inline-flex flex-wrap items-center gap-2 rounded-full border border-ink/[0.08] bg-panel px-3.5 py-1 text-[11px] text-muted">
      <span className="h-1.5 w-1.5 rounded-full bg-accent" />
      <span>
        Viewing in{" "}
        <strong className="font-medium text-ink">
          {mode === "basic"
            ? "Basic Mode (Plain Language)"
            : "Advanced Mode (Full Technical)"}
        </strong>
      </span>
      <button
        type="button"
        onClick={() => setMode(mode === "basic" ? "advanced" : "basic")}
        className="font-medium text-accent underline underline-offset-2 hover:text-ink"
      >
        Switch to {mode === "basic" ? "Advanced" : "Basic"}
      </button>
    </div>
  );
}
