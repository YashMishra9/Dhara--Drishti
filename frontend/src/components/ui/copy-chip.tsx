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
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      // Clipboard API unavailable
    }
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      title={`Copy ${value}`}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-white/[0.1] bg-[#232420] px-2.5 py-0.5 font-mono text-[11px] text-[#e5e6df] transition-colors hover:border-[#f5c527]/50 hover:text-[#f5c527]",
        className
      )}
    >
      <span>{display ?? value}</span>
      {copied ? (
        <Check className="h-3 w-3 text-[#6ed491]" />
      ) : (
        <Copy className="h-3 w-3 text-[#7e8078]" />
      )}
    </button>
  );
}
