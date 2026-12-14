"use client";

import { useMemo, useState } from "react";
import { Lock } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import type { ExperimentRunSummary } from "@/lib/data/types";
import { cn, formatDuration } from "@/lib/utils";
import { Eyebrow, SectionHeader, StatusIndicator } from "@/components/ui/badge";
import { ExperimentCharts } from "@/components/experiments/experiment-charts";

const GATE_THRESHOLDS = [
  { metric: "Minimum area kept", codeKey: "min_coverage_pct", value: "85.0%", note: "Must retain at least 85% of the reliable ground pixels mapped by the baseline run" },
  { metric: "Max speed error vs. baseline", codeKey: "max_rmse_mmyr", value: "6.6912 mm/yr", note: "Root-mean-square speed difference cannot exceed 1.75× quiet-zone background noise (3.8236 mm/yr)" },
  { metric: "Max overall bias shift", codeKey: "max_abs_bias_mmyr", value: "2.2941 mm/yr", note: "Average systematic shift across the city must stay within 0.60× background noise" },
  { metric: "Map pattern match score", codeKey: "min_spatial_r", value: "0.90", note: "Pearson correlation across 500 m blocks must closely mirror the full baseline map" },
  { metric: "Sinking hotspot accuracy", codeKey: "min_hotspot_f1", value: "0.85", note: "F1 overlap on fast-sinking patches (>= 11.4707 mm/yr = 3× quiet noise)" },
  { metric: "Max quiet-area noise", codeKey: "max_stable_std_mmyr", value: "5.7353 mm/yr", note: "Spread across stable non-sinking urban ground cannot exceed 1.50× baseline noise" },
  { metric: "Match prior published hotspot", codeKey: "require_b1_non_fail", value: "true", note: "Must agree in direction and scale with Garg et al. (2022) sinking zones" },
];

const SCOPE_FILTERS = [
  { id: "ALL", label: "All Runs" },
  { id: "PH-02 Validation", label: "Early Checks (2–3 Dates)" },
  { id: "PH-04 Completed Baseline", label: "61-Date Baseline" },
  { id: "PH-07 D3 Sweep", label: "Speed Tests" },
  { id: "PH-07 Scaling Curve", label: "Data Size Scaling" },
] as const;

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
        <Eyebrow>PROCESSING TIME, MEMORY USAGE &amp; OUTPUT QUALITY</Eyebrow>
        <h1 className="font-display text-2xl font-extrabold uppercase tracking-tight text-white sm:text-4xl">
          EXPERIMENTS &amp; RESOURCE USAGE
        </h1>
        <p className="text-sm leading-relaxed text-[#9a9c93]">
          Compare how long each experiment took (clock runtime), how much laptop memory (RAM) it
          needed, and how closely faster shortcuts match the full{" "}
          <strong className="font-medium text-white">Sentinel-1</strong> baseline across early
          2–3 date checks and full 61-date tests.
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
          eyebrow="Complete Run History"
          title="Experiment Settings &amp; Results Table"
          subtitle="Early software tests, full Delhi baseline measurements, and speed-optimization trials are kept clearly separated."
          action={
            <div className="flex flex-wrap gap-1.5 rounded-full border border-white/[0.08] bg-[#191a17] p-1">
              {SCOPE_FILTERS.map((scope) => {
                const active = scopeFilter === scope.id;
                return (
                  <button
                    key={scope.id}
                    type="button"
                    onClick={() => setScopeFilter(scope.id)}
                    className={cn(
                      "rounded-full px-3.5 py-1.5 text-xs transition-colors",
                      active
                        ? "bg-[#f5c527] font-semibold text-[#121311]"
                        : "text-[#9a9c93] hover:text-white"
                    )}
                  >
                    {scope.label}
                  </button>
                );
              })}
            </div>
          }
        />

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
              <tr>
                <th className="py-3 pr-4">Experiment Name</th>
                <th className="py-3 pr-4">Test Type &amp; Source</th>
                <th className="py-3 pr-4">Status</th>
                <th className="py-3 pr-4">Experiment Settings</th>
                <th className="py-3 pr-4 text-right">Total Time</th>
                <th className="py-3 pr-4 text-right">Unwrap Time</th>
                <th className="py-3 pr-4 text-right">Peak RAM</th>
                <th className="py-3">Quality Indicators &amp; Notes</th>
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
                      {run.epochs} dates · {run.pairs} pairs
                    </div>
                    <div className="text-[#8e9088]">
                      {run.unwrapper} · {run.multilookLooks} ({run.cacheState} start)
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
          eyebrow="PRE-REGISTERED PASS / FAIL RULES (DEC-12)"
          title="Minimum Quality Standards"
          subtitle="Faster settings must pass every rule below—calibrated from the Delhi baseline's quiet-zone noise (3.8236 mm/yr)—to qualify as a reliable shortcut."
          action={
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#242521] px-3.5 py-1.5 font-mono text-[11px] text-[#6ed491]">
              <Lock className="h-3.5 w-3.5" />
              LOCKED STANDARDS
            </span>
          }
        />

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
              <tr>
                <th className="py-2.5 pr-4">Quality Indicator</th>
                <th className="py-2.5 pr-4">Required Limit</th>
                <th className="py-2.5">What It Checks</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05]">
              {GATE_THRESHOLDS.map((t) => (
                <tr key={t.codeKey}>
                  <td className="py-3 pr-4">
                    <div className="font-medium text-white">{t.metric}</div>
                    <div className="font-mono text-[10px] text-[#7e8078]">{t.codeKey}</div>
                  </td>
                  <td className="py-3 pr-4 font-mono text-[11px] text-[#f5c527]">{t.value}</td>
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
