"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { cn } from "@/lib/utils";

export function CopyChip({
  value,
  display,
  className,
}: {
  value: string;
  display?: string;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(value);
      setFailed(false);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      setFailed(true);
    }
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      title={`Copy ${value}`}
      className={cn(
        "relative inline-flex items-center gap-1.5 rounded-full border border-ink/[0.1] bg-raised px-2.5 py-0.5 font-mono text-[11px] text-ink transition-colors hover:border-accent/50 hover:text-accent",
        className,
      )}
    >
      <span className="break-all">{failed ? value : (display ?? value)}</span>
      <span role="status" className={failed ? "text-amber" : "sr-only"}>
        {failed ? "Select to copy" : copied ? "Copied" : ""}
      </span>
      {copied ? (
        <Check className="h-3 w-3 text-accent" />
      ) : (
        <Copy className="h-3 w-3 text-muted" />
      )}
    </button>
  );
}
