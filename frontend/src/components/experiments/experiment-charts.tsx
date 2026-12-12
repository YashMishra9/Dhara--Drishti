"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import type {
  Ph04BaselineState,
  SyntheticScalingRow,
  UnwrapBackendBenchmark,
} from "@/lib/data/types";
import { SectionHeader } from "@/components/ui/badge";

const TOOLTIP_STYLE = {
  backgroundColor: "#191a17",
  borderColor: "rgba(255,255,255,0.12)",
  borderRadius: "10px",
  fontSize: "12px",
  color: "#f6f6f2",
};

function shortenStageName(raw: string): string {
  return raw
    .replace(/^run_\d+_/, "")
    .replace("_fullBurst_", "_")
    .replace("reference_secondary_slc", "ref_sec_slc")
    .replace("secondary_slc", "sec_slc")
    .replace("interferogram_coherence", "ifg_coherence");
}

export function ExperimentCharts({
  ph04,
  realPair,
  syntheticScaling,
}: {
  ph04: Ph04BaselineState;
  realPair: UnwrapBackendBenchmark[];
  syntheticScaling: SyntheticScalingRow[];
}) {
  const stageBars = ph04.stageMetrics
    .filter((m) => m.wallSec >= 10)
    .map((m) => ({
      stage: shortenStageName(m.stageName),
      wallMin: Number((m.wallSec / 60).toFixed(1)),
      cpuMin: Number((m.cpuSec / 60).toFixed(1)),
      rssGb: Number(m.peakRssGb.toFixed(2)),
    }));

  const gridSizes = ["256x256", "512x512", "1024x1024"];
  const scalingSeries = gridSizes.map((g) => {
    const rows = syntheticScaling.filter((s) => s.gridSize === g);
    const getVal = (b: string) => rows.find((r) => r.backend === b)?.wallSec ?? 0;
    return {
      grid: g,
      snaphu_py: Number(getVal("snaphu_py").toFixed(3)),
      tophu_snaphu: Number(getVal("tophu_snaphu").toFixed(3)),
      tophu_icu: Number(getVal("tophu_icu").toFixed(3)),
    };
  });

  const tradeoffPoints = realPair.map((r) => ({
    name: r.label,
    unwrapSec: Number(r.unwrapSecReal.toFixed(2)),
    utmCorrelation: Number((r.pearsonRUtmVsSnaphu ?? 1.0).toFixed(4)),
    rssMb: Number(r.peakRssMbReal.toFixed(0)),
  }));

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
        <section className="rounded-[26px] border border-white/[0.08] bg-[#191a17] p-6">
          <SectionHeader
            eyebrow="WSL2 Measured CPU Telemetry"
            title="PH-04 B0 Stage Wall vs CPU Runtime (min)"
            subtitle="All 18 compute stages complete (27,697.4 s / 7.69 h total; SNAPHU = 47.58%)"
          />
          <div className="mt-5 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stageBars} margin={{ top: 8, right: 12, left: 4, bottom: 38 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis
                  dataKey="stage"
                  tick={{ fill: "#8e9088", fontSize: 10 }}
                  axisLine={{ stroke: "rgba(255,255,255,0.1)" }}
                  tickLine={false}
                  interval={0}
                  angle={-24}
                  textAnchor="end"
                  height={48}
                />
                <YAxis
                  width={40}
                  tick={{ fill: "#8e9088", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend
                  verticalAlign="top"
                  align="right"
                  wrapperStyle={{ fontSize: 11, color: "#b7b9b2", paddingBottom: "8px" }}
                />
                <Bar
                  dataKey="wallMin"
                  name="Wall (min)"
                  fill="#f5c527"
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />
                <Bar
                  dataKey="cpuMin"
                  name="CPU (min)"
                  fill="#58697a"
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-[26px] border border-white/[0.08] bg-[#191a17] p-6">
          <SectionHeader
            eyebrow="PH-02 Synthetic Benchmark"
            title="Unwrapper Grid Scaling (seconds)"
            subtitle="Wall-clock scaling across 256² to 1024² noisy wrapped grids"
          />
          <div className="mt-5 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={scalingSeries} margin={{ top: 8, right: 20, left: 4, bottom: 16 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis
                  dataKey="grid"
                  tick={{ fill: "#8e9088", fontSize: 11 }}
                  axisLine={{ stroke: "rgba(255,255,255,0.1)" }}
                  tickLine={false}
                />
                <YAxis
                  width={36}
                  tick={{ fill: "#8e9088", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend
                  verticalAlign="top"
                  align="right"
                  wrapperStyle={{ fontSize: 11, color: "#b7b9b2", paddingBottom: "8px" }}
                />
                <Line
                  type="monotone"
                  dataKey="snaphu_py"
                  name="SNAPHU"
                  stroke="#e25b4b"
                  strokeWidth={2}
                  dot={{ r: 3.5 }}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="tophu_snaphu"
                  name="tophu + SNAPHU"
                  stroke="#f5c527"
                  strokeWidth={2}
                  dot={{ r: 3.5 }}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="tophu_icu"
                  name="tophu ICU"
                  stroke="#b5ea32"
                  strokeWidth={2.5}
                  dot={{ r: 3.5 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <section className="rounded-[26px] border border-white/[0.08] bg-[#191a17] bg-olive-glow p-6">
        <SectionHeader
          eyebrow="PH-02 Unwrapper vs PH-07 Paired Frontier"
          title="Quality vs Computational Cost Trade-Off"
          subtitle="2-epoch unwrapper agreement (left) and PH-07 D3-001..D3-006 Pareto frontier (D3-004, D3-002, D3-005)"
        />
        <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="h-64 w-full lg:col-span-6">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 12, right: 24, left: 8, bottom: 16 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" />
              <XAxis
                type="number"
                dataKey="unwrapSec"
                name="Unwrap Wall"
                unit=" s"
                tick={{ fill: "#8e9088", fontSize: 11 }}
                axisLine={{ stroke: "rgba(255,255,255,0.1)" }}
                domain={[0, 100]}
              />
              <YAxis
                width={52}
                type="number"
                dataKey="utmCorrelation"
                name="UTM Pearson r"
                tick={{ fill: "#8e9088", fontSize: 11 }}
                axisLine={false}
                domain={[0.995, 1.0005]}
              />
              <ZAxis type="number" dataKey="rssMb" range={[150, 360]} name="Peak RSS (MB)" />
              <Tooltip
                cursor={{ strokeDasharray: "3 3", stroke: "rgba(255,255,255,0.2)" }}
                contentStyle={TOOLTIP_STYLE}
              />
              <Scatter
                name="PH-02 Backends (2021-01-03 x 2021-01-15)"
                data={tradeoffPoints}
                fill="#f5c527"
                isAnimationActive={false}
              />
            </ScatterChart>
          </ResponsiveContainer>
          </div>
          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-white p-2 lg:col-span-6">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/cost_quality_pareto.png"
              alt="PH-07 Paired Cost-vs-Quality Pareto Frontier across D3-001 to D3-006"
              className="h-full w-full object-contain"
            />
          </div>
        </div>
      </section>

      <section className="rounded-[26px] border border-white/[0.08] bg-[#191a17] p-6">
        <SectionHeader
          eyebrow="PH-07 Stack-Length Scaling (DEL-05)"
          title="Empirical Warm-Coreg Runtime &amp; Memory Scaling (N = 15, 30, 61)"
          subtitle="Measured post-coreg scaling T ~ N^0.7639 (50, 110, 230 pairs; B0-N45 queued next)"
        />
        <div className="mt-5 overflow-hidden rounded-2xl border border-white/[0.08] bg-white p-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/previews/scaling_curve.png"
            alt="PH-07 Delhi NCR B0 empirical runtime and peak RSS scaling across N=15, 30, 61 epochs"
            className="mx-auto max-h-[380px] w-full object-contain"
          />
        </div>
      </section>
    </div>
  );
}
