"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { SyntheticScalingRow, UnwrapBackendBenchmark } from "@/lib/data/types";
import { SectionHeader } from "@/components/ui/badge";

const TOOLTIP_STYLE = {
  backgroundColor: "#191a17",
  borderColor: "rgba(255,255,255,0.12)",
  borderRadius: "10px",
  fontSize: "12px",
  color: "#f6f6f2",
};

export function UnwrapComparison({
  realPair,
  syntheticScaling,
}: {
  realPair: UnwrapBackendBenchmark[];
  syntheticScaling: SyntheticScalingRow[];
}) {
  const realChartData = realPair.map((r) => ({
    name:
      r.variant === "snaphu"
        ? "SNAPHU B0"
        : r.variant === "tophu_icu"
        ? "tophu ICU"
        : "tophu + SNAPHU",
    unwrapSec: Number(r.unwrapSecReal.toFixed(2)),
    rssMb: Number(r.peakRssMbReal.toFixed(0)),
  }));

  const scaling1024 = syntheticScaling.filter((s) => s.gridSize === "1024x1024");

  return (
    <section
      aria-label="Phase Unwrapping Backend Comparison"
      className="space-y-8 border-t border-white/[0.08] pt-10"
    >
      <SectionHeader
        eyebrow="SPEED COMPARISON · FIRST REAL IMAGE PAIR (2021-01-03 × 2021-01-15)"
        title="Comparing Phase Unwrapping Methods"
        subtitle="Phase Unwrapping converts wrapped colour cycles into continuous movement values. Below is the measured speed, peak memory, and result match across three open tools on an ordinary CPU."
      />

      {/* 3-Column Editorial Comparison */}
      <div className="grid grid-cols-1 gap-6 divide-y divide-white/[0.08] lg:grid-cols-3 lg:divide-x lg:divide-y-0">
        {realPair.map((b, idx) => (
          <div
            key={b.variant}
            className={
              idx === 0
                ? "lg:pr-6"
                : idx === 1
                ? "pt-6 lg:px-6 lg:pt-0"
                : "pt-6 lg:pl-6 lg:pt-0"
            }
          >
            <div className="flex items-baseline justify-between gap-2">
              <h3 className="text-base font-semibold text-white">{b.label}</h3>
              {b.variant === "tophu_icu" && (
                <span className="font-mono text-[11px] font-semibold text-[#b5ea32]">
                  30.3× faster (1-pair)
                </span>
              )}
            </div>
            <div className="mt-1 text-xs text-[#8e9088]">{b.license}</div>

            <dl className="mt-5 grid grid-cols-2 gap-4 text-xs">
              <div>
                <dt className="text-[#8e9088]">Time to unwrap</dt>
                <dd className="mt-0.5 font-mono text-xl font-semibold tabular-nums text-white">
                  {b.unwrapSecReal.toFixed(2)} s
                </dd>
              </div>
              <div>
                <dt className="text-[#8e9088]">Peak RAM used</dt>
                <dd className="mt-0.5 font-mono text-xl font-semibold tabular-nums text-white">
                  {b.peakRssMbReal.toFixed(0)} MB
                </dd>
              </div>
              <div>
                <dt
                  title="Share of points whose phase agrees closely (within ±π radians) with standard SNAPHU."
                  className="text-[#8e9088]"
                >
                  Close pixel match
                </dt>
                <dd className="mt-0.5 font-mono text-sm tabular-nums text-[#6ed491]">
                  {b.withinPiPctVsSnaphu !== null
                    ? `${b.withinPiPctVsSnaphu.toFixed(2)}%`
                    : "Reference"}
                </dd>
              </div>
              <div>
                <dt
                  title="Pearson map correlation (r) and root-mean-square error compared against SNAPHU."
                  className="text-[#8e9088]"
                >
                  Map match / Diff
                </dt>
                <dd className="mt-0.5 font-mono text-sm tabular-nums text-[#e5e6df]">
                  {b.pearsonRUtmVsSnaphu !== null
                    ? `${b.pearsonRUtmVsSnaphu.toFixed(4)} / ${b.rmseRadVsSnaphu?.toFixed(3)}`
                    : "1.0000 / 0.000"}
                </dd>
              </div>
            </dl>
            <p className="mt-4 text-xs leading-relaxed text-[#9a9c93]">{b.notes}</p>
          </div>
        ))}
      </div>

      {/* Benchmark Bar Figures */}
      <div className="grid grid-cols-1 gap-8 border-t border-white/[0.08] pt-8 lg:grid-cols-2">
        <div className="rounded-[22px] border border-white/[0.08] bg-[#191a17] p-5">
          <div className="mb-4 flex items-baseline justify-between">
            <h4 className="text-xs font-semibold text-white">
              How Long Unwrapping Took (seconds)
            </h4>
            <span className="font-mono text-[11px] text-[#8e9088]">949 × 2,821 px image</span>
          </div>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={realChartData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis dataKey="name" tick={{ fill: "#9a9c93", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#9a9c93", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar
                  dataKey="unwrapSec"
                  name="Time Taken (seconds)"
                  fill="#f5c527"
                  radius={[6, 6, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-[22px] border border-white/[0.08] bg-[#191a17] p-5">
          <div className="mb-4 flex items-baseline justify-between gap-2">
            <h4 className="text-xs font-semibold text-white">Peak Memory Usage (MB)</h4>
            <span className="font-mono text-[11px] text-[#8e9088]">
              Test grid (1024²): {scaling1024.map((s) => `${s.backend} ${s.wallSec.toFixed(2)}s`).join(" · ")}
            </span>
          </div>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={realChartData} margin={{ top: 8, right: 16, left: -8, bottom: 0 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis dataKey="name" tick={{ fill: "#9a9c93", fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#9a9c93", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar
                  dataKey="rssMb"
                  name="Peak Memory (MB)"
                  fill="#b5ea32"
                  radius={[6, 6, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </section>
  );
}
