"use client";

import { useMemo, useState } from "react";
import {
  Activity,
  ChevronDown,
  ChevronUp,
  Clock,
  Cpu,
  Layers,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Ph04BaselineState } from "@/lib/data/types";
import { cn, formatDuration } from "@/lib/utils";
import { CopyChip } from "@/components/ui/copy-chip";
import { Eyebrow, StatusIndicator } from "@/components/ui/badge";

type FocusFacet = "unwrap" | "coreg" | "ifg" | "mintpy";

const FACETS: {
  id: FocusFacet;
  label: string;
  headline: string;
  copy: string;
  icon: typeof Activity;
}[] = [
  {
    id: "unwrap",
    label: "Step 2b · Phase Unwrapping",
    headline: "PHASE UNWRAPPING",
    copy: "Phase Unwrapping converts wrapped radar cycles into a continuous map for measuring ground movement. Running SNAPHU across all 230 pairs took 13,178.27 s (47.58% of processing wall time)—making it our main target for speed improvements.",
    icon: Activity,
  },
  {
    id: "coreg",
    label: "Step 1 · Image Alignment",
    headline: "ALIGNING RADAR IMAGES",
    copy: "All 61 Sentinel-1 observation dates (122 radar burst strips) were lined up down to a tiny fraction of a pixel using ISCE2 topsStack and terrain elevation data in 3h 10.6m, with zero missing 12-day intervals.",
    icon: Layers,
  },
  {
    id: "ifg",
    label: "Step 2a · 230 Interferograms",
    headline: "230 INTERFEROGRAMS",
    copy: "Generated 230 interferograms (images comparing two radar passes within 48 days and 200 m orbit offset) on CPU in 888.67 s using SBAS (combining closely spaced pairs across 60/60 dates and 330 check loops).",
    icon: Cpu,
  },
  {
    id: "mintpy",
    label: "Step 3 · Movement Rates",
    headline: "GROUND MOVEMENT (MINTPY)",
    copy: "MintPy converted all pairs in 2,195.30 s (4.64 GB RAM): 934,462 reliable points (24.32%), peak rate -87.26 mm/yr along the radar beam (3.824 mm/yr quiet-area noise), matching Garg et al. (2022) (-83.92 mm/yr).",
    icon: Sparkles,
  },
];

export function Ph04ExperimentPanel({ ph04 }: { ph04: Ph04BaselineState }) {
  const [showLedger, setShowLedger] = useState(false);
  const [activeFacet, setActiveFacet] = useState<FocusFacet>("unwrap");

  const stage1Wall = ph04.stageMetrics
    .filter((r) => r.phaseGroup.startsWith("Stage 1"))
    .reduce((acc, r) => acc + r.wallSec, 0);
  const stage2aWall = ph04.stageMetrics
    .filter((r) => r.phaseGroup.startsWith("Stage 2a"))
    .reduce((acc, r) => acc + r.wallSec, 0);

  const areaSeries = useMemo(() => {
    let cumMin = 0;
    return ph04.stageMetrics
      .filter((m) => m.wallSec >= 10)
      .map((m) => {
        cumMin += m.wallSec / 60;
        return {
          name: m.stageName.replace("run_", "r").replace("_fullBurst_", "_"),
          stageMin: Number((m.wallSec / 60).toFixed(1)),
          cumMin: Number(cumMin.toFixed(1)),
          rssGb: Number(m.peakRssGb.toFixed(2)),
        };
      });
  }, [ph04.stageMetrics]);

  const facet = FACETS.find((f) => f.id === activeFacet) ?? FACETS[0];

  return (
    <section
      aria-label="PH-04 Active Baseline Execution"
      className="relative md:pl-6"
    >
      <div
        role="tablist"
        aria-label="PH-04 stage inspector selector"
        className="mb-4 flex items-center gap-2.5 md:absolute md:left-0 md:top-1/2 md:z-20 md:mb-0 md:-translate-y-1/2 md:flex-col"
      >
        {FACETS.map((item) => {
          const Icon = item.icon;
          const active = item.id === activeFacet;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              title={item.label}
              onClick={() => setActiveFacet(item.id)}
              className={cn(
                "flex h-11 w-11 items-center justify-center rounded-full border transition-all",
                active
                  ? "border-ink bg-ink text-canvas shadow-lg"
                  : "border-ink/[0.12] bg-raised text-muted hover:border-accent/60 hover:text-ink",
              )}
            >
              <Icon className="h-4 w-4" />
            </button>
          );
        })}
      </div>

      {/* Main matte charcoal & olive-glow architectural panel */}
      <div className="overflow-hidden rounded-[28px] border border-ink/[0.08] bg-panel bg-olive-glow p-6 sm:p-10 md:pl-12">
        <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          {/* Left Narrative Column */}
          <div className="min-w-0 space-y-5 lg:col-span-5">
            <div className="flex flex-wrap items-center gap-3">
              <Eyebrow>
                FULL BASELINE RUN · EXPERIMENT {ph04.experimentId}
              </Eyebrow>
              <StatusIndicator status="Completed" />
            </div>

            <h2 className="font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              {facet.headline}
            </h2>

            <p className="text-sm leading-relaxed text-soft">{facet.copy}</p>

            <div className="space-y-2 border-t border-ink/[0.08] pt-4 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">
                  Study Area &amp; Satellite Pass
                </span>
                <span className="font-mono text-ink">
                  Delhi NCR · Pass {ph04.track} (Ascending)
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">Comparison Location (Stable)</span>
                <CopyChip
                  value={`${ph04.referenceLatLon[0]}, ${ph04.referenceLatLon[1]}`}
                  display={`${ph04.referenceLatLon[0].toFixed(5)}°N, ${ph04.referenceLatLon[1].toFixed(5)}°E`}
                />
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">
                  Total Computing Time (Excl. Download)
                </span>
                <span className="font-mono text-ink">
                  7h 41.6m (align {formatDuration(stage1Wall)} · pairs{" "}
                  {formatDuration(stage2aWall)} · unwrap 3h 39.6m)
                </span>
              </div>
            </div>

            <div className="pt-1">
              <button
                type="button"
                onClick={() => setShowLedger((v) => !v)}
                className="inline-flex items-center gap-2 rounded-full border border-ink/[0.14] bg-raised px-5 py-2.5 text-xs font-medium text-ink transition-colors hover:border-accent/50"
              >
                {showLedger ? (
                  <ChevronUp className="h-3.5 w-3.5 text-accent" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5 text-accent" />
                )}
                <span>
                  {showLedger
                    ? "Hide step-by-step timings"
                    : `View timings for all ${ph04.stageMetrics.length} steps`}
                </span>
              </button>
            </div>
          </div>

          {/* Right Chartreuse Telemetry Card */}
          <div className="min-w-0 overflow-hidden rounded-xl border border-ink/[0.08] bg-canvas/92 p-5 sm:p-6 lg:col-span-7">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="text-xs font-medium text-ink">
                  {ph04.experimentName}
                </div>
                <div className="mt-0.5 text-[11px] text-muted">
                  Processing wall time across processing steps (minutes,
                  excluding downloads)
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-raised px-3 py-1 font-mono text-[11px] text-accent">
                <Clock className="h-3 w-3" />
                Saved {ph04.snapshotProgress.snapshotTimestampIst}
              </span>
            </div>

            {/* Chartreuse Area Curve */}
            <div className="mt-4 h-44 w-full overflow-hidden">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={areaSeries}
                  margin={{ top: 6, right: 8, left: -18, bottom: 0 }}
                >
                  <defs>
                    <linearGradient
                      id="dharaLimeFill"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="5%"
                        stopColor="var(--accent)"
                        stopOpacity={0.85}
                      />
                      <stop
                        offset="95%"
                        stopColor="var(--accent)"
                        stopOpacity={0.1}
                      />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--edge)" vertical={false} />
                  <XAxis
                    dataKey="name"
                    tick={{ fill: "var(--muted)", fontSize: 10 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: "var(--muted)", fontSize: 10 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--panel)",
                      borderColor: "var(--edge)",
                      borderRadius: "10px",
                      fontSize: "12px",
                      color: "var(--ink)",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="cumMin"
                    name="Running Total (min)"
                    stroke="var(--accent)"
                    strokeWidth={2}
                    fill="url(#dharaLimeFill)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            {/* 3-Column Tabular Readout */}
            <div className="mt-5 grid grid-cols-3 gap-4 border-t border-ink/[0.07] pt-4">
              <div>
                <div className="font-mono text-xl font-semibold tabular-nums text-ink sm:text-2xl">
                  934,462
                </div>
                <div className="mt-0.5 text-[11px] text-muted">
                  Reliable ground points (24.3%)
                </div>
              </div>
              <div>
                <div className="font-mono text-xl font-semibold tabular-nums text-ink sm:text-2xl">
                  -87.26
                </div>
                <div className="mt-0.5 text-[11px] text-muted">
                  Fastest rate mm/yr (radar beam)
                </div>
              </div>
              <div>
                <div className="font-mono text-xl font-semibold tabular-nums text-ink sm:text-2xl">
                  86.88 GB
                </div>
                <div className="mt-0.5 text-[11px] text-muted">
                  Peak temp disk (10.06 GB kept)
                </div>
              </div>
            </div>

            {/* Progress Track with signature indicator & Solar Gold CTA status chip */}
            <div className="mt-5 space-y-3">
              <div className="relative flex h-3 items-center">
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-raised">
                  <div
                    className="h-full rounded-full bg-ink"
                    style={{ width: `${ph04.snapshotProgress.percent}%` }}
                  />
                </div>
                <span
                  aria-hidden="true"
                  className="absolute h-4 w-4 -translate-x-1/2 rounded-full border-2 border-ink bg-danger shadow"
                  style={{ left: `${ph04.snapshotProgress.percent}%` }}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="inline-flex items-center rounded-full bg-accent px-3.5 py-1 text-xs font-bold text-canvas">
                  61-Date Delhi Baseline Complete · 230/230 Pairs (7.69h)
                </span>
                <span className="text-xs text-muted">
                  PH-07 complete: 0/9 D3 shortcuts pass · B2 LiCSAR r=0.975 ·
                  4-pt scaling done
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Expandable Stage Telemetry Table */}
        {showLedger && (
          <div className="mt-8 overflow-x-auto border-t border-ink/[0.08] pt-6">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
                <tr>
                  <th className="py-2 pr-4">Phase</th>
                  <th className="py-2 pr-4">Processing Step</th>
                  <th className="py-2 pr-4">Module</th>
                  <th className="py-2 pr-4 text-right">Clock Time</th>
                  <th className="py-2 pr-4 text-right">CPU Time</th>
                  <th className="py-2 pr-4 text-right">Peak RAM</th>
                  <th className="py-2 text-right">Disk Used</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink/[0.05] font-mono">
                {ph04.stageMetrics.map((row) => (
                  <tr
                    key={`${row.phaseGroup}-${row.stageName}`}
                    className="hover:bg-ink/[0.02]"
                  >
                    <td className="py-2.5 pr-4 font-sans text-muted">
                      {row.phaseGroup}
                    </td>
                    <td className="py-2.5 pr-4 text-ink">{row.stageName}</td>
                    <td className="py-2.5 pr-4 text-accent">{row.moduleId}</td>
                    <td className="py-2.5 pr-4 text-right tabular-nums text-ink">
                      {formatDuration(row.wallSec)}
                    </td>
                    <td className="py-2.5 pr-4 text-right tabular-nums text-muted">
                      {row.cpuSec === null
                        ? "Unavailable"
                        : formatDuration(row.cpuSec)}
                    </td>
                    <td className="py-2.5 pr-4 text-right tabular-nums text-ink">
                      {row.peakRssGb.toFixed(3)} GB
                    </td>
                    <td className="py-2.5 text-right tabular-nums text-soft">
                      {row.peakDiskGb.toFixed(2)} GB
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
