"use client";

import { AlertTriangle } from "lucide-react";
import { useReadingMode } from "@/lib/mode-context";
import { cn } from "@/lib/utils";

/**
 * Mandatory fixed non-collapsible caveat strip:
 * - Basic mode: fixed plain-English summary.
 * - Advanced mode: fixed 4-item technical disclosure including Validation Grade B (multi-proxy, zero 2021-2022 GNSS) & 0/9 D3 gate status.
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
          "rounded-xl border border-amber-400/25 bg-panel text-xs leading-relaxed text-soft",
          compact ? "p-3.5" : "p-5",
          className,
        )}
      >
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
          <div className="space-y-1.5">
            <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-accent">
              How to Read These Measurements Safely
            </div>
            <p>
              Sentinel-1 radar measures surface motion only along its angled
              radar beam (Line of Sight), so mapped rates are not automatically
              pure vertical ground sinking. Readings smaller than{" "}
              <span className="font-mono text-ink">±3.82 mm/yr</span> sit inside
              the stable-ground noise floor and cannot be separated reliably
              from background signal noise. These 2021–2022 archival trends are
              cross-checked against an independent European radar processor
              (COMET-LiCSAR, r=0.97) and groundwater wells (Grade B), yet still
              lack overlapping ground GPS calibration and are not real-time
              monitoring or safety ratings.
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
        "rounded-xl border border-amber-400/25 bg-panel text-xs leading-relaxed text-soft",
        compact ? "p-3.5" : "p-5",
        className,
      )}
    >
      <div className="mb-3 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-accent">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
        Technical Disclosure &amp; Validation Boundaries (4 Fixed Checks)
      </div>
      <div
        className={cn(
          "grid gap-3",
          compact ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2",
        )}
      >
        <div className="border-l-2 border-ink/15 pl-3">
          <strong className="text-ink">
            1. Line-of-Sight Geometry (Path 27 Asc · IW2):
          </strong>{" "}
          Single-track inversion recovers motion projected onto the ~39°
          incidence LOS vector (negative = away from sensor); vertical
          separation requires ascending + descending decomposition.
        </div>
        <div className="border-l-2 border-ink/15 pl-3">
          <strong className="text-ink">
            2. Uncertainty &amp; Noise Floor:
          </strong>{" "}
          Pixelwise fit uncertainty (
          <span className="font-mono text-ink">±1.625 mm/yr</span> median 1σ)
          and empirical{" "}
          <span className="font-mono text-ink">σ_stable = 3.824 mm/yr</span>{" "}
          bound quiet-area scatter (<span className="font-mono">42.5%</span> of
          valid pixels within <span className="font-mono">±3.82 mm/yr</span>).
        </div>
        <div className="border-l-2 border-ink/15 pl-3">
          <strong className="text-ink">
            3. Validation Grade B (Multi-Proxy; No 2021–2022 GNSS):
          </strong>{" "}
          Matches <span className="font-mono">Garg et al. (2022)</span> (
          <span className="font-mono">B1 PASS</span>) and independent
          COMET-LiCSAR (<span className="font-mono">B2 r=0.9748</span> across{" "}
          <span className="font-mono">526</span> 500 m blocks, RMSE{" "}
          <span className="font-mono">2.551 mm/yr</span>), plus{" "}
          <span className="font-mono">CGWB</span> wells (
          <span className="font-mono">r=-0.150, n=15</span>). Still zero
          overlapping 2021–2022 GNSS (<span className="font-mono">DELH</span>{" "}
          starts Sept 2023).
        </div>
        <div className="border-l-2 border-ink/15 pl-3">
          <strong className="text-ink">
            4. Reference Baseline Only (0/9 D3 Pass):
          </strong>{" "}
          Conventional <span className="font-mono text-accent">B0</span> is the
          sole validated product (
          <span className="font-mono">2021-01-03..2022-12-24</span>); all{" "}
          <span className="font-mono text-danger">
            9 D3 experiments (D3-001..009) FAIL
          </span>{" "}
          <span className="font-mono">quality_gate.yaml</span> (0.0% mask
          survival for <span className="font-mono">D3-008</span>; 34.0% coverage
          for <span className="font-mono">D3-009</span>).
        </div>
      </div>
    </section>
  );
}
