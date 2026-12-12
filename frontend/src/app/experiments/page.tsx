"use client";

import { useMemo, useState } from "react";
import { Lock } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import type { ExperimentRunSummary } from "@/lib/data/types";
import { cn, formatDuration } from "@/lib/utils";
import { Eyebrow, SectionHeader, StatusIndicator } from "@/components/ui/badge";
import { ExperimentCharts } from "@/components/experiments/experiment-charts";

const GATE_THRESHOLDS = [
  { metric: "min_coverage_pct", value: "85.0%", note: "Minimum valid-pixel retention relative to B0 mask" },
  { metric: "max_rmse_mmyr", value: "6.6912 mm/yr", note: "1.75x B0 sigma_stable (3.8236 mm/yr)" },
  { metric: "max_abs_bias_mmyr", value: "2.2941 mm/yr", note: "0.60x B0 sigma_stable datum tolerance" },
  { metric: "min_spatial_r", value: "0.90", note: "500 m spatial-block Pearson correlation vs B0" },
  { metric: "min_hotspot_f1", value: "0.85", note: "Spatial hotspot F1 (>= 11.4707 mm/yr = 3x sigma_stable)" },
  { metric: "max_stable_std_mmyr", value: "5.7353 mm/yr", note: "1.50x B0 sigma_stable upper noise ceiling" },
  { metric: "require_b1_non_fail", value: "true", note: "Garg et al. (2022) B1 hotspot polarity & scale non-fail" },
];

export default function ExperimentsPage() {
  const { runs, benchmarks, ph04 } = dharaClient.getExperiments();
  const [scopeFilter, setScopeFilter] = useState<string>("ALL");

  const visibleRuns = useMemo(() => {
    if (scopeFilter === "ALL") return runs;
    return runs.filter((r) => r.scope === scopeFilter);
  }, [runs, scopeFilter]);

  return (
    <div className="space-y-12">
      <section className="max-w-3xl space-y-2.5">
        <Eyebrow>COMPUTE BUDGETING &amp; QUALITY BENCHMARKS</Eyebrow>
        <h1 className="font-display text-2xl font-extrabold uppercase tracking-tight text-white sm:text-4xl">
          EXPERIMENTS &amp; COST LEDGER
        </h1>
        <p className="text-sm leading-relaxed text-[#9a9c93]">
          Measured wall runtime, CPU consumption, peak memory, and spatial correlation across
          historical PH-02 checks, the active PH-04 B0 run, and queued PH-07 budget sweeps.
        </p>
      </section>

      <ExperimentCharts
        ph04={ph04}
        realPair={benchmarks.realPair}
        syntheticScaling={benchmarks.syntheticScaling}
      />

      {/* Experiment Configuration & Benchmark Table */}
      <section className="space-y-5 border-t border-white/[0.08] pt-10">
        <SectionHeader
          eyebrow="Strict Provenance Registry"
          title="Experiment & Sweep Ledger"
          subtitle="Measured PH-02 ablations, active PH-04 snapshot telemetry, and queued PH-07 runs remain isolated."
          action={
            <div className="flex flex-wrap gap-1.5 rounded-full border border-white/[0.08] bg-[#191a17] p-1">
              {[
                "ALL",
                "PH-02 Validation",
                "PH-04 Completed Baseline",
                "PH-07 D3 Sweep",
                "PH-07 Scaling Curve",
              ].map(
                (scope) => {
                  const active = scopeFilter === scope;
                  return (
                    <button
                      key={scope}
                      type="button"
                      onClick={() => setScopeFilter(scope)}
                      className={cn(
                        "rounded-full px-3.5 py-1.5 text-xs transition-colors",
                        active
                          ? "bg-[#f5c527] font-semibold text-[#121311]"
                          : "text-[#9a9c93] hover:text-white"
                      )}
                    >
                      {scope === "ALL" ? "All Runs" : scope}
                    </button>
                  );
                }
              )}
            </div>
          }
        />

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
              <tr>
                <th className="py-3 pr-4">Experiment</th>
                <th className="py-3 pr-4">Scope &amp; Provenance</th>
                <th className="py-3 pr-4">Status</th>
                <th className="py-3 pr-4">Configuration</th>
                <th className="py-3 pr-4 text-right">Wall</th>
                <th className="py-3 pr-4 text-right">Unwrap</th>
                <th className="py-3 pr-4 text-right">Peak RSS</th>
                <th className="py-3">Quality &amp; Reference</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06]">
              {visibleRuns.map((run: ExperimentRunSummary) => (
                <tr key={run.id} className="hover:bg-white/[0.025]">
                  <td className="py-3.5 pr-4">
                    <div className="font-medium text-white">{run.name}</div>
                    <div className="font-mono text-[11px] text-[#7e8078]">{run.citationOrRef}</div>
                  </td>
                  <td className="py-3.5 pr-4">
                    <div className="text-[#e5e6df]">{run.scope}</div>
                    <div className="font-mono text-[10px] text-[#8e9088]">{run.provenance}</div>
                  </td>
                  <td className="py-3.5 pr-4">
                    <StatusIndicator status={run.status} />
                  </td>
                  <td className="py-3.5 pr-4 font-mono text-[11px] text-[#e5e6df]">
                    <div>
                      {run.epochs} ep · {run.pairs} pairs
                    </div>
                    <div className="text-[#8e9088]">
                      {run.unwrapper} · {run.multilookLooks} ({run.cacheState})
                    </div>
                  </td>
                  <td className="py-3.5 pr-4 text-right font-mono tabular-nums text-white">
                    {run.totalComputeWallSec !== null ? formatDuration(run.totalComputeWallSec) : "—"}
                  </td>
                  <td className="py-3.5 pr-4 text-right font-mono tabular-nums text-[#f5c527]">
                    {run.unwrapWallSec !== null ? formatDuration(run.unwrapWallSec) : "—"}
                  </td>
                  <td className="py-3.5 pr-4 text-right font-mono tabular-nums text-[#b7b9b2]">
                    {run.peakRssGb !== null ? `${run.peakRssGb.toFixed(2)} GB` : "—"}
                  </td>
                  <td className="max-w-xs py-3.5 text-[11px] leading-relaxed text-[#9a9c93]">
                    {run.qualityNote}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Quality Gate Registry */}
      <section className="space-y-4 border-t border-white/[0.08] pt-10">
        <SectionHeader
          eyebrow="MOD-08 Pre-Registered Thresholds (DEC-12)"
          title="Quality Gate Registry"
          subtitle="Calibrated empirically from 61-epoch Delhi NCR B0 stable-area noise (sigma_stable = 3.8236 mm/yr) and locked prior to PH-07 sweeps."
          action={
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#242521] px-3.5 py-1.5 font-mono text-[11px] text-[#6ed491]">
              <Lock className="h-3.5 w-3.5" />
              LOCKED (DEC-12)
            </span>
          }
        />

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
              <tr>
                <th className="py-2.5 pr-4">Parameter Identifier</th>
                <th className="py-2.5 pr-4">Current Value</th>
                <th className="py-2.5">Calibration Basis (PH-06)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05]">
              {GATE_THRESHOLDS.map((t) => (
                <tr key={t.metric}>
                  <td className="py-3 pr-4 font-mono text-[11px] text-white">{t.metric}</td>
                  <td className="py-3 pr-4 font-mono text-[11px] text-[#7e8078]">{t.value}</td>
                  <td className="py-3 text-[#9a9c93]">{t.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
