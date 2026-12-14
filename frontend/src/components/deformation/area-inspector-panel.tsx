"use client";

import { useMemo } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  AlertCircle,
  Download,
  FileText,
  MapPin,
  TrendingDown,
  TrendingUp,
  X,
} from "lucide-react";
import { useReadingMode } from "@/lib/mode-context";
import { cn } from "@/lib/utils";
import { CaveatBlock } from "@/components/ui/caveat-block";

export interface SelectedAreaData {
  id: string;
  title: string;
  subtitle: string;
  kind: "hotspot" | "district" | "ward" | "grid_cell" | "landmark" | "empty_nodata";
  lon: number;
  lat: number;
  validPx: number;
  medianVelMmyr: number | null;
  meanVelMmyr: number | null;
  p10VelMmyr?: number | null;
  p90VelMmyr?: number | null;
  peakNegMmyr?: number | null;
  peakPosMmyr?: number | null;
  medianStdMmyr: number | null;
  medianTcoh?: number | null;
  trendClass?: string;
  slope2021?: number | null;
  slope2022?: number | null;
  r2Linear?: number | null;
  dates?: string[];
  bperp?: number[];
  seriesMeanMm?: number[];
  seriesP25Mm?: number[];
  seriesP75Mm?: number[];
  coverageNote?: string;
}

const TREND_LABELS: Record<string, { basic: string; adv: string; tone: string }> = {
  persistent_subsiding: {
    basic: "Steady downward / away motion across 2021–2022",
    adv: "Persistent negative-LOS trajectory (multi-year linear subsidence regime)",
    tone: "text-[#f87171]",
  },
  accelerating_away: {
    basic: "Movement away speeded up during 2022",
    adv: "Accelerating negative-LOS velocity (2022 slope steeper than 2021)",
    tone: "text-[#f87171]",
  },
  variable_away: {
    basic: "Seasonal swings around an overall downward drift",
    adv: "Variable / seasonal negative-LOS deflection above noise floor",
    tone: "text-amber-300",
  },
  persistent_uplift: {
    basic: "Steady upward / toward-radar shift across 2021–2022",
    adv: "Persistent positive-LOS recovery (Dwarka-style positive gradient)",
    tone: "text-[#38bdf8]",
  },
  accelerating_toward: {
    basic: "Upward / toward-radar motion increased in 2022",
    adv: "Accelerating positive-LOS gradient (2022 > 2021)",
    tone: "text-[#38bdf8]",
  },
  variable_toward: {
    basic: "Variable positive shift toward the satellite",
    adv: "Variable positive-LOS deflection (seasonal recharge / noise mix)",
    tone: "text-[#38bdf8]",
  },
  within_noise_floor: {
    basic: "Inside background noise (±3.82 mm/yr) — no reliable movement",
    adv: "Below empirical stable-ground noise floor (|v| < 3.824 mm/yr)",
    tone: "text-[#b7b9b2]",
  },
};

function shortMonthYear(iso: string) {
  const [y, m] = iso.split("-");
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${months[Math.max(0, Number(m) - 1)]} ${y.slice(2)}`;
}

export function AreaInspectorPanel({
  area,
  onSelectQuickId,
  onClose,
}: {
  area: SelectedAreaData | null;
  onSelectQuickId: (id: string) => void;
  onClose: () => void;
}) {
  const { isAdvanced } = useReadingMode();

  const chartRows = useMemo(() => {
    if (!area?.dates?.length || !area?.seriesMeanMm?.length) return [];
    return area.dates.map((d, i) => {
      const mean = area.seriesMeanMm?.[i] ?? 0;
      const p25 = area.seriesP25Mm?.[i];
      const p75 = area.seriesP75Mm?.[i];
      return {
        date: d,
        shortDate: shortMonthYear(d),
        meanMm: mean,
        band: p25 !== undefined && p75 !== undefined ? [p25, p75] : undefined,
        p25Mm: p25,
        p75Mm: p75,
        bperp: area.bperp?.[i],
      };
    });
  }, [area]);

  if (!area) return null;

  const medVel = area.medianVelMmyr;
  const isNeg = medVel !== null && medVel <= -3.8236;
  const isPos = medVel !== null && medVel >= 3.8236;
  const lineColor = isNeg ? "#f87171" : isPos ? "#38bdf8" : "#d4d4c8";
  const trendInfo = TREND_LABELS[area.trendClass ?? "within_noise_floor"] ?? TREND_LABELS.within_noise_floor;

  function handleDownloadAreaCsv() {
    if (!area || !area.dates?.length || !area.seriesMeanMm?.length) return;
    const lines = [
      `# Dhara-Drishti Selected Area 61-Epoch LOS Displacement Export`,
      `# Area: ${area.title.replace(/#/g, "")} (${area.kind})`,
      `# Coordinates (WGS84): lat=${area.lat.toFixed(5)}, lon=${area.lon.toFixed(5)} | Valid Pixels=${area.validPx}`,
      `# Velocity Summary (LOS mm/yr): median=${area.medianVelMmyr ?? ""}, mean=${area.meanVelMmyr ?? ""}, uncertainty_1sigma=+/-${area.medianStdMmyr ?? ""} mm/yr`,
      `# Noise Floor (sigma_stable): +/-3.8236 mm/yr | Geometry: Sentinel-1 Track 27 Ascending (LOS only, not pure vertical)`,
      `# Validation Grade: C (2021-01-03..2022-12-24; no overlapping 2021-2022 GNSS)`,
      `# License: Copernicus Sentinel-1 (ESA/ASF) | Exports: MIT License`,
      `epoch_index,date_utc,cumulative_mean_los_mm,p25_los_mm,p75_los_mm,bperp_m`,
    ];
    for (let i = 0; i < area.dates.length; i++) {
      lines.push(
        [
          i + 1,
          area.dates[i],
          area.seriesMeanMm[i] ?? "",
          area.seriesP25Mm?.[i] ?? "",
          area.seriesP75Mm?.[i] ?? "",
          area.bperp?.[i] ?? "",
        ].join(",")
      );
    }
    const blob = new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const safeId = area.id.toLowerCase().replace(/[^a-z0-9_-]+/g, "_");
    a.href = url;
    a.download = `dhara_drishti_${safeId}_61epochs.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section
      aria-label="Selected area ground movement summary and 61-date time series"
      className="border-t border-white/[0.08] bg-[#151613] px-5 py-6 lg:px-10"
    >
      <div className="mx-auto max-w-[1440px] space-y-5">
        {/* Header Row + Quick Jumps */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 font-mono text-[10px] uppercase text-[#f5c527]">
                <MapPin className="h-3 w-3" />
                {area.kind.replace("_", " ")}
              </span>
              <span className="font-mono text-[11px] text-[#8e9088]">
                {area.lat.toFixed(4)}° N, {area.lon.toFixed(4)}° E
              </span>
            </div>
            <h2 className="font-display text-lg font-bold text-white sm:text-xl">{area.title}</h2>
            <p className="text-xs text-[#9a9c93]">{area.subtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="hidden text-[11px] text-[#7e8078] sm:inline">Quick jump:</span>
            {[
              { id: "NEG-01", label: "Kapashera (NEG-01)" },
              { id: "POS-01", label: "Dwarka Uplift (POS-01)" },
              { id: "DIST_SOUTH_WEST", label: "South West District" },
              { id: "REF_POINT", label: "Reference Control" },
            ].map((q) => (
              <button
                key={q.id}
                type="button"
                onClick={() => onSelectQuickId(q.id)}
                className={cn(
                  "rounded-full border px-3 py-1 text-[11px] transition-colors",
                  area.id === q.id
                    ? "border-[#f5c527] bg-[#f5c527]/15 font-semibold text-[#f5c527]"
                    : "border-white/[0.1] bg-[#1a1b18] text-[#b7b9b2] hover:border-white/25 hover:text-white"
                )}
              >
                {q.label}
              </button>
            ))}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close area inspector"
              className="ml-1 inline-flex h-7 w-7 items-center justify-center rounded-full border border-white/[0.12] bg-[#1a1b18] text-[#9a9c93] hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Empty / NoData Coverage Message */}
        {area.kind === "empty_nodata" || area.validPx < 10 ? (
          <div className="flex items-start gap-3 rounded-[20px] border border-white/[0.08] bg-[#191a17] p-5 text-xs text-[#d6d8cf]">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#f5c527]" />
            <div className="space-y-1">
              <div className="font-semibold text-white">
                Insufficient Valid Radar Observations Here ({area.validPx} pixels)
              </div>
              <p className="text-[#9a9c93]">
                {area.coverageNote ??
                  "This spot sits over open cropland, seasonal vegetation, or masked low-coherence terrain with fewer than 25 reliable pixels in the 2021–2022 stack. Select an urban ward, hotspot outline, or search a Delhi locality above."}
              </p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left Stats Column */}
            <div className="space-y-4 rounded-[20px] border border-white/[0.08] bg-[#191a17] p-5 lg:col-span-4">
              <div className="flex items-baseline justify-between border-b border-white/[0.07] pb-3">
                <div>
                  <div className="text-[11px] text-[#8e9088]">
                    {isAdvanced ? "Median LOS Velocity" : "Average Yearly Rate (Along Radar Beam)"}
                  </div>
                  <div
                    className={cn(
                      "mt-1 font-mono text-2xl font-bold tabular-nums",
                      isNeg ? "text-[#f87171]" : isPos ? "text-[#38bdf8]" : "text-white"
                    )}
                  >
                    {medVel !== null ? `${medVel > 0 ? "+" : ""}${medVel.toFixed(2)} mm/yr` : "—"}
                  </div>
                </div>
                {isNeg ? (
                  <TrendingDown className="h-5 w-5 text-[#f87171]" />
                ) : isPos ? (
                  <TrendingUp className="h-5 w-5 text-[#38bdf8]" />
                ) : (
                  <Activity className="h-5 w-5 text-[#9a9c93]" />
                )}
              </div>

              <div className={cn("text-xs font-medium leading-relaxed", trendInfo.tone)}>
                {isAdvanced ? trendInfo.adv : trendInfo.basic}
              </div>

              <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 border-t border-white/[0.07] pt-3 text-xs">
                <div>
                  <dt className="text-[11px] text-[#8e9088]">
                    {isAdvanced ? "Peak Negative / Max away" : "Strongest sinking spot"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-white">
                    {area.peakNegMmyr !== null && area.peakNegMmyr !== undefined
                      ? `${area.peakNegMmyr.toFixed(1)} mm/yr`
                      : "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] text-[#8e9088]">
                    {isAdvanced ? "Median Fit Uncertainty (1σ)" : "Measurement Uncertainty"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-[#f5c527]">
                    {area.medianStdMmyr !== null ? `±${area.medianStdMmyr.toFixed(2)} mm/yr` : "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] text-[#8e9088]">
                    {isAdvanced ? "Valid Masked Pixels" : "Reliable Ground Points"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-[#6ed491]">
                    {area.validPx.toLocaleString("en-US")} px
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] text-[#8e9088]">
                    {isAdvanced ? "Temporal Coherence" : "Signal Consistency"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-white">
                    {area.medianTcoh !== undefined && area.medianTcoh !== null
                      ? area.medianTcoh.toFixed(2)
                      : "—"}
                  </dd>
                </div>
                {isAdvanced && (
                  <>
                    <div>
                      <dt className="text-[11px] text-[#8e9088]">P10 / P90 LOS Spread</dt>
                      <dd className="mt-0.5 font-mono text-[#d6d8cf]">
                        {area.p10VelMmyr?.toFixed(1) ?? "—"} .. {area.p90VelMmyr?.toFixed(1) ?? "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] text-[#8e9088]">2021 vs 2022 Slope (R²)</dt>
                      <dd className="mt-0.5 font-mono text-[#d6d8cf]">
                        {area.slope2021 !== undefined ? `${area.slope2021} / ${area.slope2022}` : "—"}
                        {area.r2Linear !== undefined ? ` (${area.r2Linear})` : ""}
                      </dd>
                    </div>
                  </>
                )}
              </dl>

              <p className="border-t border-white/[0.07] pt-3 text-[11px] leading-relaxed text-[#8e9088]">
                Period: <span className="font-mono text-[#d6d8cf]">2021-01-03 → 2022-12-24</span> (61
                Sentinel-1 dates). Compare rate against the{" "}
                <span className="font-mono text-white">±3.82 mm/yr</span> quiet-ground noise floor.
              </p>
            </div>

            {/* Right 61-Epoch Chart Column */}
            <div className="rounded-[20px] border border-white/[0.08] bg-[#191a17] p-5 lg:col-span-8">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-white">
                    {isAdvanced
                      ? "61-Epoch Cumulative LOS Displacement (geo_timeseries_ramp_demErr.h5)"
                      : "Total Ground Change Over 2 Years (2021–2022)"}
                  </h3>
                  <p className="mt-0.5 text-[11px] text-[#9a9c93]">
                    {isAdvanced
                      ? `Mean pixel cumulative shift in millimetres across ${area.validPx.toLocaleString("en-US")} masked pixels (negative = away from radar).`
                      : "How the ground shifted across 61 satellite passes relative to January 2021 (negative values show downward / away movement)."}
                  </p>
                </div>
                <span className="font-mono text-[10px] text-[#8e9088]">Units: mm (LOS)</span>
              </div>
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleDownloadAreaCsv}
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.12] bg-[#141512] px-3 py-1 text-[11px] font-medium text-white transition-colors hover:border-[#f5c527] hover:text-[#f5c527]"
                >
                  <Download className="h-3 w-3" />
                  <span>Download 61-Date CSV</span>
                </button>
                <a
                  href="/downloads/dhara_drishti_delhi_ncr_brief.pdf"
                  download
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.12] bg-[#141512] px-3 py-1 text-[11px] font-medium text-[#b7b9b2] transition-colors hover:border-[#f5c527] hover:text-[#f5c527]"
                >
                  <FileText className="h-3 w-3" />
                  <span>Regional Brief (PDF)</span>
                </a>
              </div>

              {chartRows.length > 0 ? (
                <div className="h-[240px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart
                      data={chartRows}
                      margin={{ top: 8, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
                      <XAxis
                        dataKey="shortDate"
                        tick={{ fill: "#8e9088", fontSize: 10 }}
                        minTickGap={28}
                        stroke="rgba(255,255,255,0.12)"
                      />
                      <YAxis
                        tick={{ fill: "#8e9088", fontSize: 10 }}
                        stroke="rgba(255,255,255,0.12)"
                        unit=" mm"
                      />
                      <ReferenceLine y={0} stroke="rgba(255,255,255,0.28)" strokeDasharray="4 4" />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#141512",
                          border: "1px solid rgba(255,255,255,0.14)",
                          borderRadius: "12px",
                          fontSize: "11px",
                          color: "#f6f6f2",
                        }}
                        formatter={(value, name) => {
                          if (name === "meanMm") return [`${value} mm`, "Mean LOS shift"];
                          if (name === "p25Mm") return [`${value} mm`, "25th pct"];
                          if (name === "p75Mm") return [`${value} mm`, "75th pct"];
                          return [String(value), String(name)];
                        }}
                        labelFormatter={(_, payload) => {
                          const row = payload?.[0]?.payload as
                            | { date?: string; bperp?: number }
                            | undefined;
                          if (!row) return "";
                          return isAdvanced && row.bperp !== undefined
                            ? `${row.date} · Bperp ${row.bperp} m`
                            : String(row.date);
                        }}
                      />
                      {isAdvanced && chartRows[0]?.p25Mm !== undefined && (
                        <>
                          <Area
                            type="monotone"
                            dataKey="p75Mm"
                            stroke="none"
                            fill={lineColor}
                            fillOpacity={0.14}
                          />
                          <Area
                            type="monotone"
                            dataKey="p25Mm"
                            stroke="none"
                            fill="#191a17"
                            fillOpacity={1}
                          />
                        </>
                      )}
                      <Line
                        type="monotone"
                        dataKey="meanMm"
                        stroke={lineColor}
                        strokeWidth={2.2}
                        dot={isAdvanced ? { r: 2, fill: lineColor } : false}
                        activeDot={{ r: 4, fill: "#f5c527" }}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex h-[240px] items-center justify-center text-xs text-[#8e9088]">
                  61-epoch series unavailable for this district outside valid SAR swath.
                </div>
              )}
            </div>
          </div>
        )}

        {/* Always-visible Non-Collapsible Caveat Block (Report §6.4) */}
        <CaveatBlock compact />
      </div>
    </section>
  );
}
