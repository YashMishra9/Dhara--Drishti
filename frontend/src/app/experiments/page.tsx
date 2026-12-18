"use client";

import { useMemo, useState } from "react";
import { Lock } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import type { ExperimentRunSummary } from "@/lib/data/types";
import { cn, formatDuration } from "@/lib/utils";
import { Eyebrow, SectionHeader, StatusIndicator } from "@/components/ui/badge";
import { useReadingMode } from "@/lib/mode-context";
import { CaveatBlock } from "@/components/ui/caveat-block";
import { ExperimentCharts } from "@/components/experiments/experiment-charts";
import { usePublishPageContext } from "@/lib/chat/chat-context";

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
  const { isAdvanced } = useReadingMode();
  const { runs, benchmarks, ph04 } = dharaClient.getExperiments();
  const [scopeFilter, setScopeFilter] = useState<string>("ALL");

  const visibleRuns = useMemo(() => {
    if (scopeFilter === "ALL") return runs;
    return runs.filter((r) => r.scope === scopeFilter);
  }, [runs, scopeFilter]);

  usePublishPageContext("/experiments", {
    pageTitle: "Experiments & Resource Usage",
    summary: `Comparing B0 baseline, failed D3-001..007 quality-gate runs, and 4-point stack scaling (filter: ${scopeFilter}, ${visibleRuns.length} runs shown).`,
    experimentScope: scopeFilter,
  });

  return (
    <div className="space-y-10">
      <section className="space-y-5">
        <div className="max-w-3xl space-y-2">
          <Eyebrow>PROCESSING TIME, MEMORY USAGE &amp; HONEST GATE VERDICTS</Eyebrow>
          <h1 className="font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
            EXPERIMENTS &amp; RESOURCE USAGE
          </h1>
          <p className="text-sm leading-relaxed text-muted">
            Measured runtime, RAM, and accuracy against the{" "}
            <strong className="font-medium text-ink">Sentinel-1 B0 Baseline</strong>. All 9
            evaluated <span className="font-mono text-ink">D3</span> shortcuts (
            <span className="font-mono text-ink">D3-001..009</span>, incl.{" "}
            <span className="font-mono text-ink">tophu ICU + Goldstein</span> &amp;{" "}
            <span className="font-mono text-ink">D3-008</span> mask collapse) fail the locked{" "}
            <span className="font-mono text-ink">DEC-12</span> quality gate;{" "}
            <span className="font-mono text-ink">30.3×</span> refers strictly to a single-pair
            benchmark, and <span className="font-mono text-ink">B0-N15/N30/N45</span> measure stack
            scaling rather than optimisation.
          </p>
        </div>

        {/* High-Signal 3-Column Experiment Status Scorecard */}
        <div className="grid grid-cols-1 gap-4 border-y border-ink/[0.08] py-4 sm:grid-cols-3 sm:divide-x sm:divide-ink/[0.08]">
          <div className="sm:pr-5">
            <div className="text-[11px] uppercase tracking-wider text-muted">
              Reference Baseline (B0)
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-accent">
              7h 41.6m · Grade B
            </div>
            <div className="mt-0.5 text-xs text-muted">
              934,462 valid px · B1 PASS · B2 LiCSAR r=0.975
            </div>
          </div>
          <div className="sm:px-5">
            <div className="text-[11px] uppercase tracking-wider text-muted">
              D3 Budget Shortcuts (DEC-12 Gate)
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-danger">
              0 / 9 Passed Gate
            </div>
            <div className="mt-0.5 text-xs text-muted">
              D3-001..009 all FAIL (D3-004 F1=0.495; D3-009 cov=34%)
            </div>
          </div>
          <div className="sm:pl-5">
            <div className="text-[11px] uppercase tracking-wider text-muted">
              Scaling &amp; 1-Pair Benchmark
            </div>
            <div className="mt-1 font-mono text-xl font-bold text-ink">
              T ∝ N^0.7654
            </div>
            <div className="mt-0.5 text-xs text-muted">
              4-pt curve (15..61 dates); 30.3× on 1 pair only
            </div>
          </div>
        </div>
      </section>

      {!isAdvanced && (
        <section className="rounded-xl border border-ink/[0.08] bg-panel px-5 py-4 text-xs leading-relaxed text-soft">
          <strong className="text-ink">Plain Summary of Speed Tests:</strong> Our slow full-detail
          baseline (<span className="font-mono text-accent">B0 · 7h 41.6m</span>) is the only
          setting that passes all accuracy rules. We tested 9 faster or filtered shortcuts ({" "}
          <span className="font-mono text-danger">D3-001 to D3-009</span>, incl.{" "}
          <span className="font-mono text-danger">tophu ICU</span> &amp; coherence masking): every one either
          dropped too many reliable city points, smeared hotspots, or collapsed
          during final map stitching. Switch to <strong className="text-ink">Advanced</strong>{" "}
          above to inspect exact mathematical pass/fail limits.
        </section>
      )}

      <ExperimentCharts
        ph04={ph04}
        realPair={benchmarks.realPair}
        syntheticScaling={benchmarks.syntheticScaling}
      />

      {/* Experiment Configuration & Benchmark Table */}
      <section className="space-y-5 border-t border-ink/[0.08] pt-10">
        <SectionHeader
          eyebrow="Complete Run History · Failures Shown Openly"
          title="Experiment Settings &amp; Gate Verdicts"
          subtitle="Distinguishes the B0 baseline, all 9 FAIL D3 experiments (D3-001..009), 1-pair unwrapper benchmarks, and N=15/30/45 scaling runs."
          action={
            <div className="flex flex-wrap gap-1.5 rounded-full border border-ink/[0.08] bg-panel p-1">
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
                        ? "bg-accent font-semibold text-canvas"
                        : "text-muted hover:text-ink"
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
            <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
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
            <tbody className="divide-y divide-ink/[0.06]">
              {visibleRuns.map((run: ExperimentRunSummary) => {
                const isFail = run.status === "Failed";
                const isRef = run.id === "ph04-delhi-b0";
                return (
                <tr
                  key={run.id}
                  className={cn(
                    "transition-colors hover:bg-ink/[0.03]",
                    isFail && "border-l-2 border-l-danger/70 bg-[#241616]/35",
                    isRef && "border-l-2 border-l-accent bg-[#162119]/30"
                  )}
                >
                  <td className="py-3.5 pl-3 pr-4">
                    <div className="font-medium text-ink">{run.name}</div>
                    <div className="font-mono text-[11px] text-muted">{run.citationOrRef}</div>
                  </td>
                  <td className="py-3.5 pr-4">
                    <div className="text-ink">{run.scope}</div>
                    <div className="font-mono text-[11px] text-muted">{run.provenance}</div>
                  </td>
                  <td className="py-3.5 pr-4">
                    <StatusIndicator status={run.status} />
                  </td>
                  <td className="py-3.5 pr-4 font-mono text-[11px] text-ink">
                    <div>
                      {run.epochs} dates · {run.pairs} pairs
                    </div>
                    <div className="text-muted">
                      {run.unwrapper} · {run.multilookLooks} ({run.cacheState} start)
                    </div>
                  </td>
                  <td className="py-3.5 pr-4 text-right font-mono tabular-nums text-ink">
                    {run.totalComputeWallSec !== null ? formatDuration(run.totalComputeWallSec) : "—"}
                  </td>
                  <td className="py-3.5 pr-4 text-right font-mono tabular-nums text-accent">
                    {run.unwrapWallSec !== null ? formatDuration(run.unwrapWallSec) : "—"}
                  </td>
                  <td className="py-3.5 pr-4 text-right font-mono tabular-nums text-soft">
                    {run.peakRssGb !== null ? `${run.peakRssGb.toFixed(2)} GB` : "—"}
                  </td>
                  <td className="max-w-xs py-3.5 text-[11px] leading-relaxed text-muted">
                    {run.qualityNote}
                  </td>
                </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Quality Gate Registry (Detailed thresholds in Advanced Mode) */}
      {isAdvanced && (
        <section className="space-y-4 border-t border-ink/[0.08] pt-10">
          <SectionHeader
            eyebrow="PRE-REGISTERED PASS / FAIL RULES (DEC-12)"
            title="Minimum Quality Standards"
            subtitle="Faster settings must pass every rule below—calibrated from the Delhi baseline's quiet-zone noise (3.8236 mm/yr)—to qualify as a reliable shortcut."
            action={
              <span className="inline-flex items-center gap-1.5 rounded-full bg-raised px-3.5 py-1.5 font-mono text-[11px] text-accent">
                <Lock className="h-3.5 w-3.5" />
                LOCKED STANDARDS
              </span>
            }
          />

          {isAdvanced && (
            <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px]">
              <span className="text-muted">Reproducible configs:</span>
              <a
                href="/downloads/configs/baseline_b0.yaml"
                download
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-ink hover:border-accent hover:text-accent"
              >
                baseline_b0.yaml
              </a>
              <a
                href="/downloads/configs/delhi_ncr_d3.yaml"
                download
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-ink hover:border-accent hover:text-accent"
              >
                delhi_ncr_d3.yaml
              </a>
              <a
                href="/downloads/configs/quality_gate.yaml"
                download
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-ink hover:border-accent hover:text-accent"
              >
                quality_gate.yaml
              </a>
              <a
                href="/api/v1/experiments.json"
                target="_blank"
                rel="noreferrer"
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-accent hover:border-accent"
              >
                /api/v1/experiments.json
              </a>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
                <tr>
                  <th className="py-2.5 pr-4">Quality Indicator</th>
                  <th className="py-2.5 pr-4">Required Limit</th>
                  <th className="py-2.5">What It Checks</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink/[0.05]">
                {GATE_THRESHOLDS.map((t) => (
                  <tr key={t.codeKey}>
                    <td className="py-3 pr-4">
                      <div className="font-medium text-ink">{t.metric}</div>
                      <div className="font-mono text-[11px] text-muted">{t.codeKey}</div>
                    </td>
                    <td className="py-3 pr-4 font-mono text-[11px] text-accent">{t.value}</td>
                    <td className="py-3 text-muted">{t.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <CaveatBlock />
    </div>
  );
}
