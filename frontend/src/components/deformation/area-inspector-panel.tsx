"use client";

import { useEffect, useMemo, useState } from "react";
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
  Bookmark,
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
import { saveLocationRecord } from "@/lib/saved-locations";
import rasterMeta from "@/data/verified/delhi_b0_raster_meta.json";

export interface SelectedAreaData {
  id: string;
  title: string;
  subtitle: string;
  kind:
    "hotspot" | "district" | "ward" | "grid_cell" | "landmark" | "empty_nodata";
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

const TREND_LABELS: Record<
  string,
  { basic: string; adv: string; tone: string }
> = {
  persistent_subsiding: {
    basic: "Steady downward / away motion across 2021–2022",
    adv: "Persistent negative-LOS trajectory (multi-year linear subsidence regime)",
    tone: "text-danger",
  },
  accelerating_away: {
    basic: "Movement away speeded up during 2022",
    adv: "Accelerating negative-LOS velocity (2022 slope steeper than 2021)",
    tone: "text-danger",
  },
  variable_away: {
    basic: "Seasonal swings around an overall downward drift",
    adv: "Variable / seasonal negative-LOS deflection above noise floor",
    tone: "text-amber",
  },
  persistent_uplift: {
    basic: "Steady upward / toward-radar shift across 2021–2022",
    adv: "Persistent positive-LOS recovery (Dwarka-style positive gradient)",
    tone: "text-ocean",
  },
  accelerating_toward: {
    basic: "Upward / toward-radar motion increased in 2022",
    adv: "Accelerating positive-LOS gradient (2022 > 2021)",
    tone: "text-ocean",
  },
  variable_toward: {
    basic: "Variable positive shift toward the satellite",
    adv: "Variable positive-LOS deflection (seasonal recharge / noise mix)",
    tone: "text-ocean",
  },
  within_noise_floor: {
    basic: "Inside background noise (±3.82 mm/yr) — no reliable movement",
    adv: "Below empirical stable-ground noise floor (|v| < 3.824 mm/yr)",
    tone: "text-soft",
  },
};

function shortMonthYear(iso: string) {
  const [y, m] = iso.split("-");
  const months = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
  ];
  return `${months[Math.max(0, Number(m) - 1)]} ${y.slice(2)}`;
}

interface HydrometSummary {
  start_date: string;
  end_date: string;
  total_precip_mm: number;
  seasonal: Array<{
    year: number;
    season: string;
    total_precip_mm: number;
    rainy_days_ge_1mm: number;
  }>;
  reference_well_summary?: {
    well_count: number;
    rising_water_table_wells: number;
    deepening_water_table_wells: number;
    median_depth_mbgl: number | null;
  } | null;
  caveat: string;
}

interface InfraSummary {
  summary_counts_by_threshold_m?: Record<
    string,
    { total_hotspots: number; subsidence_los: number; uplift_los: number }
  >;
  features: Array<{
    properties: {
      corridor_id: string;
      name: string;
      corridor_type: string;
      network: string;
      length_km: number;
      min_hotspot_distance_m: number | null;
      nearest_hotspot_id: string | null;
      subsidence_within_250m: number;
      subsidence_within_500m: number;
      subsidence_within_1000m: number;
    };
  }>;
  caveat: string;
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
  const [savedNotice, setSavedNotice] = useState(false);
  const [hydromet, setHydromet] = useState<HydrometSummary | null>(null);
  const [infra, setInfra] = useState<InfraSummary | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/data/delhi_monsoon_hydromet.json")
      .then((r) => (r.ok ? r.json() : null))
      .then((data: HydrometSummary | null) => {
        if (active && data) setHydromet(data);
      })
      .catch(() => {});
    fetch("/data/delhi_infra_proximity.geojson")
      .then((r) => (r.ok ? r.json() : null))
      .then((data: InfraSummary | null) => {
        if (active && data) setInfra(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const chartRows = useMemo(() => {
    if (!area?.dates?.length || !area?.seriesMeanMm?.length) return [];
    return area.dates.map((d, i) => {
      const mean = area.seriesMeanMm?.[i] ?? null;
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

  if (!area)
    return (
      <div className="surface p-5 text-sm text-muted">
        Select a locality or a valid grid cell to inspect measurements.
      </div>
    );

  const medVel = area.medianVelMmyr;
  const isNeg = medVel !== null && medVel <= -3.8236;
  const isPos = medVel !== null && medVel >= 3.8236;
  const lineColor = isNeg
    ? "var(--danger)"
    : isPos
      ? "var(--ocean)"
      : "var(--soft)";
  const trendInfo = (area.trendClass && TREND_LABELS[area.trendClass]) || {
    tone: "text-muted",
    adv: "Trend classification unavailable",
    basic: "Trend classification unavailable",
  };

  function handleDownloadAreaCsv() {
    if (!area || !area.dates?.length || !area.seriesMeanMm?.length) return;
    const lines = [
      `# Dhara-Drishti Selected Area 61-Epoch LOS Displacement Export`,
      `# Area: ${area.title.replace(/#/g, "")} (${area.kind})`,
      `# Coordinates (WGS84): lat=${area.lat.toFixed(5)}, lon=${area.lon.toFixed(5)} | Valid Pixels=${area.validPx}`,
      `# Velocity Summary (LOS mm/yr): median=${area.medianVelMmyr ?? ""}, mean=${area.meanVelMmyr ?? ""}, uncertainty_1sigma=+/-${area.medianStdMmyr ?? ""} mm/yr`,
      `# Noise Floor (sigma_stable): +/-3.8236 mm/yr | Geometry: Sentinel-1 Track 27 Ascending (LOS only, not pure vertical)`,
      `# Validation Grade: ${rasterMeta.validation_grade} | ${rasterMeta.city_id} / ${rasterMeta.run_id} | ${area.kind === "grid_cell" ? "~700 m block mean" : "archived area mean"} (2021-01-03..2022-12-24; no overlapping 2021-2022 GNSS)`,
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
        ].join(","),
      );
    }
    const blob = new Blob([lines.join("\n") + "\n"], {
      type: "text/csv;charset=utf-8;",
    });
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
      className="border-t border-ink/[0.08] bg-raised px-5 py-6 lg:px-10"
    >
      <div className="mx-auto max-w-[1440px] space-y-5">
        {/* Header Row + Quick Jumps */}
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full border border-ink/[0.1] bg-ink/[0.04] px-2.5 py-0.5 font-mono text-[11px] uppercase text-accent">
                <MapPin className="h-3 w-3" />
                {area.kind.replace("_", " ")}
              </span>
              <span className="font-mono text-[11px] text-muted">
                {area.lat.toFixed(4)}° N, {area.lon.toFixed(4)}° E
              </span>
            </div>
            <h2 className="font-display text-lg font-bold text-ink sm:text-xl">
              {area.title}
            </h2>
            <p className="text-xs text-muted">{area.subtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="hidden text-[11px] text-muted sm:inline">
              Quick jump:
            </span>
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
                    ? "border-accent bg-accent/15 font-semibold text-accent"
                    : "border-ink/[0.1] bg-panel text-soft hover:border-ink/25 hover:text-ink",
                )}
              >
                {q.label}
              </button>
            ))}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close area inspector"
              className="ml-1 inline-flex h-7 w-7 items-center justify-center rounded-full border border-ink/[0.12] bg-panel text-muted hover:text-ink"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Empty / NoData Coverage Message */}
        {area.kind === "empty_nodata" || area.validPx < 10 ? (
          <div className="flex items-start gap-3 rounded-xl border border-ink/[0.08] bg-panel p-5 text-xs text-soft">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
            <div className="space-y-1">
              <div className="font-semibold text-ink">
                Insufficient Valid Radar Observations Here ({area.validPx}{" "}
                pixels)
              </div>
              <p className="text-muted">
                {area.coverageNote ??
                  "This spot sits over open cropland, seasonal vegetation, or masked low-coherence terrain with fewer than 25 reliable pixels in the 2021–2022 stack. Select an urban ward, hotspot outline, or search a Delhi locality above."}
              </p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left Stats Column */}
            <div className="min-w-0 space-y-4 rounded-xl border border-ink/[0.08] bg-panel p-5 lg:col-span-4">
              <div className="flex items-baseline justify-between border-b border-ink/[0.07] pb-3">
                <div>
                  <div className="text-[11px] text-muted">
                    {isAdvanced
                      ? "Median LOS Velocity"
                      : "Average Yearly Rate (Along Radar Beam)"}
                  </div>
                  <div
                    className={cn(
                      "mt-1 font-mono text-2xl font-bold tabular-nums",
                      isNeg ? "text-danger" : isPos ? "text-ocean" : "text-ink",
                    )}
                  >
                    {medVel !== null
                      ? `${medVel > 0 ? "+" : ""}${medVel.toFixed(2)} mm/yr`
                      : "—"}
                  </div>
                </div>
                {isNeg ? (
                  <TrendingDown className="h-5 w-5 text-danger" />
                ) : isPos ? (
                  <TrendingUp className="h-5 w-5 text-ocean" />
                ) : (
                  <Activity className="h-5 w-5 text-muted" />
                )}
              </div>

              <div
                className={cn(
                  "text-xs font-medium leading-relaxed",
                  trendInfo.tone,
                )}
              >
                {isAdvanced ? trendInfo.adv : trendInfo.basic}
              </div>

              <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 border-t border-ink/[0.07] pt-3 text-xs">
                <div>
                  <dt className="text-[11px] text-muted">
                    {isAdvanced
                      ? "Peak Negative / Max away"
                      : "Strongest motion away"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-ink">
                    {area.peakNegMmyr !== null && area.peakNegMmyr !== undefined
                      ? `${area.peakNegMmyr.toFixed(1)} mm/yr`
                      : "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] text-muted">
                    {isAdvanced
                      ? "Median Fit Uncertainty (1σ)"
                      : "Measurement Uncertainty"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-accent">
                    {area.medianStdMmyr !== null
                      ? `±${area.medianStdMmyr.toFixed(2)} mm/yr`
                      : "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] text-muted">
                    {isAdvanced
                      ? "Valid Masked Pixels"
                      : "Reliable Ground Points"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-accent">
                    {area.validPx.toLocaleString("en-US")} px
                  </dd>
                </div>
                <div>
                  <dt className="text-[11px] text-muted">
                    {isAdvanced ? "Temporal Coherence" : "Signal Consistency"}
                  </dt>
                  <dd className="mt-0.5 font-mono text-ink">
                    {area.medianTcoh !== undefined && area.medianTcoh !== null
                      ? area.medianTcoh.toFixed(2)
                      : "—"}
                  </dd>
                </div>
                {isAdvanced && (
                  <>
                    <div>
                      <dt className="text-[11px] text-muted">
                        P10 / P90 LOS Spread
                      </dt>
                      <dd className="mt-0.5 font-mono text-soft">
                        {area.p10VelMmyr?.toFixed(1) ?? "—"} ..{" "}
                        {area.p90VelMmyr?.toFixed(1) ?? "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[11px] text-muted">
                        2021 vs 2022 Slope (R²)
                      </dt>
                      <dd className="mt-0.5 font-mono text-soft">
                        {area.slope2021 !== undefined
                          ? `${area.slope2021} / ${area.slope2022}`
                          : "—"}
                        {area.r2Linear !== undefined
                          ? ` (${area.r2Linear})`
                          : ""}
                      </dd>
                    </div>
                  </>
                )}
              </dl>

              <p className="border-t border-ink/[0.07] pt-3 text-[11px] leading-relaxed text-muted">
                Period:{" "}
                <span className="font-mono text-soft">
                  2021-01-03 → 2022-12-24
                </span>{" "}
                (61 Sentinel-1 dates). Compare rate against the{" "}
                <span className="font-mono text-ink">±3.82 mm/yr</span>{" "}
                quiet-ground noise floor.
              </p>
            </div>

            {/* Right 61-Epoch Chart Column */}
            <div className="min-w-0 rounded-xl border border-ink/[0.08] bg-panel p-5 lg:col-span-8">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-ink">
                    {isAdvanced
                      ? "61-Epoch Cumulative LOS Displacement (geo_timeseries_ramp_demErr.h5)"
                      : "Total Ground Change Over 2 Years (2021–2022)"}
                  </h3>
                  <p className="mt-0.5 text-[11px] text-muted">
                    {isAdvanced
                      ? `Mean pixel cumulative shift in millimetres across ${area.validPx.toLocaleString("en-US")} masked pixels (negative = away from radar).`
                      : "How the ground shifted across 61 satellite passes relative to January 2021 (negative values indicate motion away from the satellite)."}
                  </p>
                </div>
                <span className="font-mono text-[11px] text-muted">
                  Units: mm (LOS)
                </span>
              </div>
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleDownloadAreaCsv}
                  className="inline-flex items-center gap-1.5 rounded-full border border-ink/[0.12] bg-canvas px-3 py-1 text-[11px] font-medium text-ink transition-colors hover:border-accent hover:text-accent"
                >
                  <Download className="h-3 w-3" />
                  <span>Download 61-Date CSV</span>
                </button>
                <a
                  href="/downloads/dhara_drishti_delhi_ncr_brief.pdf"
                  download
                  className="inline-flex items-center gap-1.5 rounded-full border border-ink/[0.12] bg-canvas px-3 py-1 text-[11px] font-medium text-soft transition-colors hover:border-accent hover:text-accent"
                >
                  <FileText className="h-3 w-3" />
                  <span>Regional Brief (PDF)</span>
                </a>
                <button
                  type="button"
                  onClick={() => {
                    saveLocationRecord({
                      id: area.id,
                      label: area.title,
                      kind: area.kind,
                      lat: area.lat,
                      lon: area.lon,
                      medianVelMmyr: area.medianVelMmyr,
                      medianStdMmyr: area.medianStdMmyr,
                      savedRunId: rasterMeta.run_id,
                      savedAtIso: new Date().toISOString(),
                    });
                    setSavedNotice(true);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-full border border-ink/[0.12] bg-canvas px-3 py-1 text-[11px] font-medium text-soft transition-colors hover:border-accent hover:text-accent"
                >
                  <Bookmark className="h-3 w-3" />
                  <span>
                    {savedNotice ? "Saved to watch-list" : "Save location"}
                  </span>
                </button>
              </div>

              {chartRows.length > 0 ? (
                <div className="space-y-3 min-w-0 max-w-full">
                  <div className="h-[240px] w-full overflow-hidden">
                    <ResponsiveContainer width="100%" height="100%">
                      <ComposedChart
                        data={chartRows}
                        margin={{ top: 8, right: 16, left: -12, bottom: 4 }}
                      >
                        <CartesianGrid
                          stroke="var(--edge)"
                          strokeDasharray="3 3"
                        />
                        <XAxis
                          dataKey="shortDate"
                          tick={{ fill: "var(--muted)", fontSize: 10 }}
                          minTickGap={28}
                          stroke="var(--edge)"
                        />
                        <YAxis
                          tick={{ fill: "var(--muted)", fontSize: 10 }}
                          stroke="var(--edge)"
                          unit=" mm"
                        />
                        <ReferenceLine
                          y={0}
                          stroke="var(--edge)"
                          strokeDasharray="4 4"
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--canvas)",
                            border: "1px solid var(--edge)",
                            borderRadius: "12px",
                            fontSize: "11px",
                            color: "var(--ink)",
                          }}
                          formatter={(value, name) => {
                            if (name === "meanMm")
                              return [`${value} mm`, "Mean LOS shift"];
                            if (name === "p25Mm")
                              return [`${value} mm`, "25th pct"];
                            if (name === "p75Mm")
                              return [`${value} mm`, "75th pct"];
                            return [String(value), String(name)];
                          }}
                          labelFormatter={(_, payload) => {
                            const row = payload?.[0]?.payload as
                              { date?: string; bperp?: number } | undefined;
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
                              fill="var(--panel)"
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
                          activeDot={{ r: 4, fill: "var(--accent)" }}
                        />
                      </ComposedChart>
                    </ResponsiveContainer>
                  </div>
                  <details className="mt-2 text-xs text-soft">
                    <summary className="cursor-pointer font-medium text-ink">
                      View 61-epoch displacement table (text alternative)
                    </summary>
                    <div className="scroll mt-2 max-h-48">
                      <table>
                        <thead>
                          <tr>
                            <th>Date</th>
                            <th>Mean LOS (mm)</th>
                            <th>P25..P75 (mm)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {chartRows.map((row) => (
                            <tr key={row.date}>
                              <td className="font-mono text-[11px]">
                                {row.date}
                              </td>
                              <td className="font-mono">{row.meanMm ?? "—"}</td>
                              <td className="font-mono text-muted">
                                {row.p25Mm !== undefined &&
                                row.p75Mm !== undefined
                                  ? `${row.p25Mm} .. ${row.p75Mm}`
                                  : "—"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </details>
                </div>
              ) : (
                <div className="flex h-[240px] items-center justify-center text-xs text-muted">
                  61-epoch series unavailable for this district outside valid
                  SAR swath.
                </div>
              )}
            </div>
          </div>
        )}

        {/* Collapsible X2 Hydromet & Infrastructure Screening Context (REC-6.2) */}
        {(hydromet || infra) && (
          <details className="rounded-xl border border-ink/[0.08] bg-panel px-4 py-3 text-xs text-soft">
            <summary className="cursor-pointer font-medium text-ink">
              2021–2022 Rainfall, CGWB &amp; Transit Screening Context (X2)
            </summary>
            <div className="mt-3 grid grid-cols-1 gap-4 border-t border-ink/[0.07] pt-3 md:grid-cols-2">
              {hydromet && (
                <div className="space-y-1.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                    Monsoon &amp; Groundwater Screening
                  </div>
                  <p className="text-[11px] leading-relaxed">
                    2021–2022 Open-Meteo / ERA5 rainfall total:{" "}
                    <strong className="font-mono text-ink">
                      {hydromet.total_precip_mm.toFixed(1)} mm
                    </strong>{" "}
                    (2021 JJAS:{" "}
                    <span className="font-mono">
                      {hydromet.seasonal
                        .find(
                          (s) => s.year === 2021 && s.season === "monsoon_jjas",
                        )
                        ?.total_precip_mm.toFixed(1) ?? "—"}{" "}
                      mm
                    </span>
                    ; 2022 JJAS:{" "}
                    <span className="font-mono">
                      {hydromet.seasonal
                        .find(
                          (s) => s.year === 2022 && s.season === "monsoon_jjas",
                        )
                        ?.total_precip_mm.toFixed(1) ?? "—"}{" "}
                      mm
                    </span>
                    ).
                  </p>
                  {hydromet.reference_well_summary && (
                    <p className="text-[11px] text-muted">
                      CGWB monitoring wells (
                      {hydromet.reference_well_summary.well_count} records):{" "}
                      {hydromet.reference_well_summary.rising_water_table_wells}{" "}
                      shallower/recovering,{" "}
                      {
                        hydromet.reference_well_summary
                          .deepening_water_table_wells
                      }{" "}
                      deepening (median depth{" "}
                      {hydromet.reference_well_summary.median_depth_mbgl ?? "—"}{" "}
                      m bgl).
                    </p>
                  )}
                </div>
              )}
              {infra && (
                <div className="space-y-1.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                    OSM Rail &amp; Metro Proximity Screening
                  </div>
                  <p className="text-[11px] leading-relaxed">
                    Across {infra.features.length} clipped OpenStreetMap rail
                    &amp; metro corridors:{" "}
                    <strong className="font-mono text-ink">
                      {infra.summary_counts_by_threshold_m?.["250"]
                        ?.total_hotspots ?? 0}
                    </strong>{" "}
                    hotspots within 250 m,{" "}
                    <strong className="font-mono text-ink">
                      {infra.summary_counts_by_threshold_m?.["500"]
                        ?.total_hotspots ?? 0}
                    </strong>{" "}
                    within 500 m,{" "}
                    <strong className="font-mono text-ink">
                      {infra.summary_counts_by_threshold_m?.["1000"]
                        ?.total_hotspots ?? 0}
                    </strong>{" "}
                    within 1 km.
                  </p>
                  {area.kind === "hotspot" && (
                    <div className="text-[11px] text-muted">
                      {infra.features
                        .filter(
                          (f) => f.properties.nearest_hotspot_id === area.id,
                        )
                        .slice(0, 2)
                        .map((f) => (
                          <div
                            key={f.properties.corridor_id}
                            className="font-mono"
                          >
                            • Nearest for {f.properties.name}:{" "}
                            {f.properties.min_hotspot_distance_m ?? "—"} m
                          </div>
                        ))}
                    </div>
                  )}
                </div>
              )}
            </div>
            <p className="mt-2.5 text-[11px] text-muted">
              Geographic &amp; seasonal context only (OpenStreetMap ODbL-1.0 ·
              Open-Meteo ERA5 CC-BY-4.0 · CGWB/NWIC): proximity or seasonal
              alignment never establishes building safety, rail stability, or
              proof of causation.
            </p>
          </details>
        )}

        {/* Always-visible Non-Collapsible Caveat Block (Report §6.4) */}
        <CaveatBlock compact />
      </div>
    </section>
  );
}
