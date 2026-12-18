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
  backgroundColor: "var(--panel)",
  borderColor: "rgba(255,255,255,0.12)",
  borderRadius: "10px",
  fontSize: "12px",
  color: "var(--ink)",
};

function shortenStageName(raw: string): string {
  return raw
    .replace(/^run_\d+_/, "")
    .replace("reference_secondary_slc", "ref_sec_slc")
    .replace("extract_stack_valid_region", "valid_reg")
    .replace("merge_reference_secondary_slc", "merge_slc")
    .replace("interferogram_coherence", "ifg_coh")
    .replace("filtering_unwrapping", "unwrap")
    .replace("estimate_deformation", "mintpy")
    .replace("fullBurst_geo2rdr", "burst_coreg")
    .replace("fullBurst_resample", "burst_resamp")
    .replace("overlap_geo2rdr", "ovl_coreg")
    .replace("overlap_resample", "ovl_resamp")
    .replace("pairs_misreg", "misreg")
    .replace("average_baseline", "avg_base")
    .replace("topo_reference", "topo_ref")
    .replace("unpack_sec_slc", "unpack");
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
      cpuMin: m.cpuSec===null?null:Number((m.cpuSec / 60).toFixed(1)),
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
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-ink/[0.08] bg-panel p-6">
          <SectionHeader
            eyebrow="Baseline Step Timings (Ubuntu Laptop CPU)"
            title="How Long Each Baseline Step Took (min)"
            subtitle="All 18 steps finished in 7.69 h clock time. CPU work exceeds clock time when multiple worker cores run together; Phase Unwrapping was 47.58% of the wait."
          />
          <div className="mt-5 h-[300px] w-full">
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={stageBars} margin={{ top: 8, right: 14, left: 16, bottom: 56 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis
                  dataKey="stage"
                  tick={{ fill: "var(--muted)", fontSize: 10 }}
                  axisLine={{ stroke: "rgba(255,255,255,0.1)" }}
                  tickLine={false}
                  interval={0}
                  angle={-32}
                  textAnchor="end"
                  height={68}
                />
                <YAxis
                  width={40}
                  tick={{ fill: "var(--muted)", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend
                  verticalAlign="top"
                  align="right"
                  wrapperStyle={{ fontSize: 11, color: "var(--soft)", paddingBottom: "8px" }}
                />
                <Bar
                  dataKey="wallMin"
                  name="Clock Wait Time (min)"
                  fill="var(--accent)"
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />
                <Bar
                  dataKey="cpuMin"
                  name="Total CPU Core Work (min)"
                  fill="#58697a"
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-[26px] border border-ink/[0.08] bg-panel p-6">
          <SectionHeader
            eyebrow="Synthetic Speed Benchmark"
            title="How Image Size Affects Unwrapping Speed"
            subtitle="Time taken (seconds) across test images from 256×256 up to 1024×1024 pixels"
          />
          <div className="mt-5 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={scalingSeries} margin={{ top: 8, right: 20, left: 4, bottom: 16 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis
                  dataKey="grid"
                  tick={{ fill: "var(--muted)", fontSize: 11 }}
                  axisLine={{ stroke: "rgba(255,255,255,0.1)" }}
                  tickLine={false}
                />
                <YAxis
                  width={36}
                  tick={{ fill: "var(--muted)", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend
                  verticalAlign="top"
                  align="right"
                  wrapperStyle={{ fontSize: 11, color: "var(--soft)", paddingBottom: "8px" }}
                />
                <Line
                  type="monotone"
                  dataKey="snaphu_py"
                  name="SNAPHU"
                  stroke="var(--danger)"
                  strokeWidth={2}
                  dot={{ r: 3.5 }}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="tophu_snaphu"
                  name="tophu + SNAPHU"
                  stroke="var(--accent)"
                  strokeWidth={2}
                  dot={{ r: 3.5 }}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="tophu_icu"
                  name="tophu ICU"
                  stroke="var(--accent)"
                  strokeWidth={2.5}
                  dot={{ r: 3.5 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <section className="rounded-xl border border-ink/[0.08] bg-panel p-6">
        <SectionHeader
          eyebrow="1-Pair Unwrapper Benchmark vs. Full-Stack Gate Failures"
          title="Cost vs. Quality Trade-Off (0 / 9 D3 Pass Gate)"
          subtitle="Left: 1-pair speed vs match. Right: All 8 full-stack gate sweeps (D3-001..007 & D3-009 tophu_icu) failed the DEC-12 F1 >= 0.85 or 85% coverage rule; D3-008 hit 0% mask overlap."
        />
        <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="h-64 w-full lg:col-span-6">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 12, right: 24, left: 8, bottom: 16 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" />
              <XAxis
                type="number"
                dataKey="unwrapSec"
                name="Time Taken"
                unit=" s"
                tick={{ fill: "var(--muted)", fontSize: 11 }}
                axisLine={{ stroke: "rgba(255,255,255,0.1)" }}
                domain={[0, 100]}
              />
              <YAxis
                width={52}
                type="number"
                dataKey="utmCorrelation"
                name="Map Match Score (r)"
                tick={{ fill: "var(--muted)", fontSize: 11 }}
                axisLine={false}
                domain={[0.995, 1.0005]}
              />
              <ZAxis type="number" dataKey="rssMb" range={[150, 360]} name="Peak Memory (MB)" />
              <Tooltip
                cursor={{ strokeDasharray: "3 3", stroke: "rgba(255,255,255,0.2)" }}
                contentStyle={TOOLTIP_STYLE}
              />
              <Scatter
                name="2-Date Unwrappers (2021-01-03 vs 2021-01-15)"
                data={tradeoffPoints}
                fill="var(--accent)"
                isAnimationActive={false}
              />
            </ScatterChart>
          </ResponsiveContainer>
          </div>
          <div className="overflow-hidden rounded-xl border border-ink/[0.08] bg-ink p-2 lg:col-span-6">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/cost_quality_pareto.png"
              alt="Speed versus map quality comparison across Delhi NCR shortcut tests"
              className="h-full w-full object-contain"
            />
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-ink/[0.08] bg-panel p-6">
        <SectionHeader
          eyebrow="4-Point Baseline Scaling Evidence (Not Optimisation)"
          title="How Processing Time &amp; Memory Grow With More Dates (N = 15, 30, 45, 61)"
          subtitle="Measured post-coregistration scaling across B0 subsets: T ~ N^0.7654 and T ~ E^0.6965 (50, 110, 169, 230 pairs), while peak RAM holds near 4.6–5.4 GB."
        />
        <div className="mt-5 overflow-hidden rounded-xl border border-ink/[0.08] bg-ink p-2">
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
