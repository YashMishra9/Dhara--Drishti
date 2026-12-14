"use client";

import { AlertTriangle } from "lucide-react";
import { useReadingMode } from "@/lib/mode-context";
import { cn } from "@/lib/utils";

/**
 * Mandatory fixed non-collapsible caveat strip:
 * - Basic mode: fixed 3-sentence plain-English summary (Report §6.4).
 * - Advanced mode: fixed 4-item technical disclosure including Validation Grade C & 0/7 D3 gate status.
 */
export function CaveatBlock({
  compact = false,
  className,
}: {
  compact?: boolean;
  className?: string;
}) {
  const { isAdvanced } = useReadingMode();

  if (!isAdvanced) {
    return (
      <section
        aria-label="Important map and measurement limitations"
        className={cn(
          "rounded-[20px] border border-amber-400/25 bg-[#1b1c18] text-xs leading-relaxed text-[#d6d8cf]",
          compact ? "p-3.5" : "p-5",
          className
        )}
      >
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#f5c527]" />
          <div className="space-y-1.5">
            <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#f5c527]">
              How to Read These Measurements Safely
            </div>
            <p>
              Sentinel-1 radar measures surface motion only along its angled radar beam (Line of
              Sight), so mapped rates are not automatically pure vertical ground sinking. Readings
              smaller than{" "}
              <span className="font-mono text-white">±3.82 mm/yr</span> sit inside the
              stable-ground noise floor and cannot be separated reliably from background signal
              noise. These 2021–2022 archival trends lack independent overlapping GPS calibration
              (Validation Grade C) and are not real-time monitoring or infrastructure safety
              ratings.
            </p>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section
      aria-label="Technical limitations and validation disclaimers"
      className={cn(
        "rounded-[20px] border border-amber-400/25 bg-[#191a17] text-xs leading-relaxed text-[#d6d8cf]",
        compact ? "p-3.5" : "p-5",
        className
      )}
    >
      <div className="mb-3 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#f5c527]">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
        Technical Disclosure &amp; Validation Boundaries (4 Fixed Checks)
      </div>
      <div className={cn("grid gap-3", compact ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2")}>
        <div className="border-l-2 border-white/15 pl-3">
          <strong className="text-white">1. Line-of-Sight Geometry (Path 27 Asc · IW2):</strong>{" "}
          Single-track inversion recovers motion projected onto the ~39° incidence LOS vector
          (negative = away from sensor); vertical separation requires ascending + descending
          decomposition.
        </div>
        <div className="border-l-2 border-white/15 pl-3">
          <strong className="text-white">2. Uncertainty &amp; Noise Floor:</strong> Pixelwise fit
          uncertainty (<span className="font-mono text-white">±1.625 mm/yr</span> median 1σ) and
          empirical <span className="font-mono text-white">σ_stable = 3.824 mm/yr</span> bound
          quiet-area scatter (<span className="font-mono">42.5%</span> of valid pixels within{" "}
          <span className="font-mono">±3.82 mm/yr</span>).
        </div>
        <div className="border-l-2 border-white/15 pl-3">
          <strong className="text-white">3. Validation Grade C (No 2021–2022 GNSS):</strong>{" "}
          Regional literature checks pass (<span className="font-mono">B1 PASS</span>), but{" "}
          <span className="font-mono">DELH</span> GNSS begins Sept 2023 and uncontrolled CGWB well
          correlation is weak (<span className="font-mono">r = 0.276, n = 10</span>).
        </div>
        <div className="border-l-2 border-white/15 pl-3">
          <strong className="text-white">4. Reference Baseline Only (0/7 D3 Pass):</strong>{" "}
          Conventional <span className="font-mono text-[#6ed491]">B0</span> is the sole validated
          product (<span className="font-mono">2021-01-03..2022-12-24</span>);{" "}
          <span className="font-mono text-[#f87171]">D3-001..007 FAIL</span>{" "}
          <span className="font-mono">quality_gate.yaml</span>.
        </div>
      </div>
    </section>
  );
}
