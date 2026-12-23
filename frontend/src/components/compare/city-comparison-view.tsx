"use client";
import { additions } from "@/lib/data/releases";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  Download,
  Droplets,
  Layers,
  MapPinned,
  Satellite,
  Scale,
} from "lucide-react";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
import ph08Evidence from "@/data/verified/ph08_city_evidence.json";
import localitiesRaw from "@/../public/data/delhi_ncr_localities.json";
import { CaveatBlock } from "@/components/ui/caveat-block";

interface LocalityRow {
  id: string;
  name: string;
  subtitle: string;
  kind: string;
  center: number[];
  valid_px: number;
  median_vel_mmyr: number | null;
  peak_neg_mmyr: number | null;
  median_std_mmyr: number | null;
  timeseries_key: string | null;
}

const LOCALITIES = localitiesRaw as LocalityRow[];

export function CityComparisonView({
  cities,
  raster,
}: {
  cities: CityProfile[];
  raster: DelhiB0RasterMeta;
}) {
  const [kindFilter, setKindFilter] = useState<
    "all" | "hotspot" | "district" | "landmark" | "ward"
  >("hotspot");
  const [query, setQuery] = useState("");
  const [selectedIds, setSelectedIds] = useState<string[]>([
    "NEG-01",
    "POS-01",
    "DIST_SOUTH_WEST",
    "DIST_FARIDABAD",
  ]);

  const delhi = cities.find((c) => c.cityId === "delhi_ncr")!;
  const kolkata = cities.find((c) => c.cityId === "kolkata")!;
  const ahmedabad = cities.find((c) => c.cityId === "ahmedabad")!;

  const filteredLocalities = useMemo(() => {
    const q = query.trim().toLowerCase();
    return LOCALITIES.filter((row) => {
      if (row.valid_px <= 0) return false;
      if (kindFilter !== "all" && row.kind !== kindFilter) return false;
      if (
        q &&
        !row.name.toLowerCase().includes(q) &&
        !row.id.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    })
      .sort((a, b) => (a.median_vel_mmyr ?? 0) - (b.median_vel_mmyr ?? 0))
      .slice(0, 60);
  }, [kindFilter, query]);

  const comparedRows = useMemo(
    () => LOCALITIES.filter((r) => selectedIds.includes(r.id)),
    [selectedIds],
  );

  function toggleCompare(id: string) {
    setSelectedIds((prev) =>
      prev.includes(id)
        ? prev.filter((item) => item !== id)
        : prev.length >= 6
          ? [...prev.slice(1), id]
          : [...prev, id],
    );
  }

  function downloadComparisonCsv() {
    const header =
      "id,name,kind,valid_px,median_los_mmyr,peak_neg_los_mmyr,uncertainty_1sigma_mmyr,center_lat,center_lon,run_id";
    const lines = comparedRows.map((r) =>
      [
        r.id,
        `"${r.name.replaceAll('"', '""')}"`,
        r.kind,
        r.valid_px,
        r.median_vel_mmyr ?? "",
        r.peak_neg_mmyr ?? "",
        r.median_std_mmyr ?? "",
        r.center[1].toFixed(5),
        r.center[0].toFixed(5),
        raster.run_id,
      ].join(","),
    );
    const blob = new Blob([`${header}\n${lines.join("\n")}\n`], {
      type: "text/csv;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "dhara-delhi-area-comparison.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }

  return (
    <div className="space-y-8">
      <header className="space-y-2 border-b border-ink/10 pb-6">
        <p className="kicker">Cross-City Evidence &amp; Area Comparison</p>
        <h1 className="font-display text-2xl font-semibold text-ink sm:text-3xl">
          City Readiness Matrix &amp; Delhi Locality Comparison
        </h1>
        <p className="max-w-3xl text-sm text-soft">
          Compare cities strictly by product type, sensor geometry, observation
          window, and reference pixel assumptions. Separate local B0 products
          from external checks. Different tracks and reference points prevent
          direct comparison of absolute movement.
        </p>
      </header>

      {/* Cross-City Honest Matrix */}
      <section className="surface min-w-0 space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Scale className="h-4 w-4 text-accent" />
            <h2>Three Target Cities — Evidence Scope Separation</h2>
          </div>
          <span className="font-mono text-[11px] text-muted">
            PH-08 Multi-City Transfer Matrix
          </span>
        </div>

        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>City</th>
                <th>Current Product Tier</th>
                <th>Orbit &amp; Observation Span</th>
                <th>Measured Coverage / Extent</th>
                <th>Reference &amp; Validation Context</th>
                <th>CGWB &amp; NISAR Catalog</th>
              </tr>
            </thead>
            <tbody>
              {Object.values(additions).map(({ meta, dataset, pair_count }) => (
                <tr key={meta.city_id}>
                  <td>{cities.find((c) => c.cityId === meta.city_id)?.name}</td>
                  <td>
                    Released B0 · {dataset}
                    <div>{meta.run_id}</div>
                  </td>
                  <td>
                    {meta.geometry} · {meta.epoch_start} – {meta.epoch_end} ·{" "}
                    {meta.epoch_count} dates · {pair_count} pairs
                  </td>
                  <td>
                    {meta.summary_stats.valid_pixel_count} px (
                    {meta.summary_stats.coverage_pct.toFixed(2)}%) ·{" "}
                    {meta.posting_m} m · EPSG:{meta.source_crs_epsg}
                  </td>
                  <td>
                    {meta.reference_latlon.join(", ")} ·{" "}
                    {meta.validation_disclaimer}
                  </td>
                  <td>Independent context only</td>
                </tr>
              ))}

              <tr>
                <td>
                  <div className="font-semibold text-ink">{delhi.name}</div>
                  <div className="text-[11px] text-accent">
                    Primary B0 Reference
                  </div>
                </td>
                <td className="text-xs">
                  <span className="rounded-full bg-accent/15 px-2 py-0.5 font-medium text-accent">
                    Full 61-date B0
                  </span>
                  <div className="mt-1 text-[11px] text-muted">
                    ISCE2 topsStack + SNAPHU + MintPy (38.7 m UTM grid)
                  </div>
                </td>
                <td className="font-mono text-xs">
                  {delhi.trackLabel}
                  <div className="text-[11px] text-muted">
                    2021-01-03..2022-12-24 (61 epochs, 230 pairs)
                  </div>
                </td>
                <td className="font-mono text-xs">
                  {raster.summary_stats.valid_pixel_count.toLocaleString(
                    "en-US",
                  )}{" "}
                  px ({raster.summary_stats.coverage_pct.toFixed(1)}%)
                  <div className="text-[11px] text-muted">
                    Min {raster.summary_stats.velocity_min_mmyr.toFixed(2)} ..
                    Max +{raster.summary_stats.velocity_max_mmyr.toFixed(2)}{" "}
                    mm/yr LOS
                  </div>
                </td>
                <td className="text-xs text-soft">
                  <div>
                    Ref: 28.6186° N, 77.0328° E · Floor ±
                    {raster.sigma_stable_mmyr} mm/yr
                  </div>
                  <div className="text-[11px] text-muted">
                    Grade B via B2 COMET-LiCSAR r=
                    {ph08Evidence.delhi_b2.pearson_r_vs_b0_500m} (n=
                    {ph08Evidence.delhi_b2.n_pairs_used} pairs) + B1 literature;
                    0 GNSS overlap.
                  </div>
                </td>
                <td className="text-xs text-soft">
                  <div>
                    <Droplets className="inline h-3 w-3 text-ocean" />{" "}
                    {ph08Evidence.cgwb_counts.delhi_ncr.manual_2021_2022} manual
                    + {ph08Evidence.cgwb_counts.delhi_ncr.telemetry_2022_2025}{" "}
                    telemetry wells
                  </div>
                  <div className="text-[11px] text-muted">
                    <Satellite className="inline h-3 w-3 text-accent" /> NISAR
                    GUNW:{" "}
                    {
                      ph08Evidence.nisar_gunw_catalog_2026_12_18.delhi_ncr
                        .granules
                    }{" "}
                    granules (Oct–Dec 2026)
                  </div>
                </td>
              </tr>

              {!additions.kolkata && (
                <tr>
                  <td>
                    <div className="font-semibold text-ink">{kolkata.name}</div>
                    <div className="text-[11px] text-amber">
                      External B2 Product Only
                    </div>
                  </td>
                  <td className="text-xs">
                    <span className="rounded-full bg-amber/15 px-2 py-0.5 font-medium text-amber">
                      External LiCSAR B2
                    </span>
                    <div className="mt-1 text-[11px] text-muted">
                      COMET-LiCSAR {ph08Evidence.kolkata_b2.licsar_frame} (~100
                      m); local 61-epoch ASF B0 (~19 GB) deferred.
                    </div>
                  </td>
                  <td className="font-mono text-xs">
                    {kolkata.trackLabel}
                    <div className="text-[11px] text-muted">
                      {ph08Evidence.kolkata_b2.date_span[0]}..
                      {ph08Evidence.kolkata_b2.date_span[1]} (
                      {ph08Evidence.kolkata_b2.n_pairs_used} pairs)
                    </div>
                  </td>
                  <td className="font-mono text-xs">
                    {ph08Evidence.kolkata_b2.b2_valid_pixels_aoi_100m.toLocaleString(
                      "en-US",
                    )}{" "}
                    px ({ph08Evidence.kolkata_b2.b2_coverage_pct_aoi_100m}%)
                    <div className="text-[11px] text-muted">
                      Median +{ph08Evidence.kolkata_b2.b2_vel_median_mmyr} mm/yr
                      · Min {ph08Evidence.kolkata_b2.b2_vel_min_mmyr} mm/yr (no
                      GACOS)
                    </div>
                  </td>
                  <td className="text-xs text-soft">
                    <div>
                      Screened ref:{" "}
                      {ph08Evidence.kolkata_b2.reference_latlon[0]}° N,{" "}
                      {ph08Evidence.kolkata_b2.reference_latlon[1]}° E
                    </div>
                    <div className="text-[11px] text-muted">
                      Literature (Thakur 2026): -2.8 to -5.5 mm/yr LOS mean; not
                      directly visualised against 38.7 m Delhi B0 grid.
                    </div>
                  </td>
                  <td className="text-xs text-soft">
                    <div>
                      <Droplets className="inline h-3 w-3 text-ocean" />{" "}
                      {ph08Evidence.cgwb_counts.kolkata.manual_2021_2022} active
                      manual +{" "}
                      {ph08Evidence.cgwb_counts.kolkata.telemetry_2023_2025}{" "}
                      telemetry wells
                    </div>
                    <div className="text-[11px] text-muted">
                      <Satellite className="inline h-3 w-3 text-accent" /> NISAR
                      GUNW:{" "}
                      {
                        ph08Evidence.nisar_gunw_catalog_2026_12_18.kolkata
                          .granules
                      }{" "}
                      granules (Oct–Nov 2026)
                    </div>
                  </td>
                </tr>
              )}

              {!additions.ahmedabad && (
                <tr>
                  <td>
                    <div className="font-semibold text-ink">
                      {ahmedabad.name}
                    </div>
                    <div className="text-[11px] text-soft">
                      3-Epoch Screening Only
                    </div>
                  </td>
                  <td className="text-xs">
                    <span className="rounded-full bg-raised px-2 py-0.5 font-medium text-soft">
                      Screening Check Only
                    </span>
                    <div className="mt-1 text-[11px] text-muted">
                      Config-only Track 34 IW3 test; 58-epoch velocity withheld.
                    </div>
                  </td>
                  <td className="font-mono text-xs">
                    {ahmedabad.trackLabel}
                    <div className="text-[11px] text-muted">
                      {ph08Evidence.ahmedabad_screening.epoch_dates[0]}..
                      {ph08Evidence.ahmedabad_screening.epoch_dates[2]} (3
                      epochs)
                    </div>
                  </td>
                  <td className="font-mono text-xs">
                    {ph08Evidence.ahmedabad_screening.valid_pixel_count.toLocaleString(
                      "en-US",
                    )}{" "}
                    px ({ph08Evidence.ahmedabad_screening.coverage_pct}%)
                    <div className="text-[11px] text-muted">
                      Median coherence{" "}
                      {
                        ph08Evidence.ahmedabad_screening
                          .median_temporal_coherence
                      }
                    </div>
                  </td>
                  <td className="text-xs text-soft">
                    <div>
                      Locked AMD-REF-01:{" "}
                      {
                        ph08Evidence.ahmedabad_screening
                          .locked_reference_latlon[0]
                      }
                      ° N,{" "}
                      {
                        ph08Evidence.ahmedabad_screening
                          .locked_reference_latlon[1]
                      }
                      ° E (tcoh{" "}
                      {ph08Evidence.ahmedabad_screening.ref_temporal_coherence})
                    </div>
                    <div className="text-[11px] text-muted">
                      Literature (Pandit 2025): -15 to -35 mm/yr; full stack
                      blocked by ASF throttling.
                    </div>
                  </td>
                  <td className="text-xs text-soft">
                    <div>
                      <Droplets className="inline h-3 w-3 text-ocean" />{" "}
                      {ph08Evidence.cgwb_counts.ahmedabad.manual_2021_2022}{" "}
                      active manual +{" "}
                      {ph08Evidence.cgwb_counts.ahmedabad.telemetry_2023_2025}{" "}
                      telemetry wells
                    </div>
                    <div className="text-[11px] text-muted">
                      <Satellite className="inline h-3 w-3 text-accent" /> NISAR
                      GUNW:{" "}
                      {
                        ph08Evidence.nisar_gunw_catalog_2026_12_18.ahmedabad
                          .granules
                      }{" "}
                      granules (Oct–Nov 2026)
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-amber/30 bg-amber/10 p-3 text-xs text-soft">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber" />
          <span>
            <strong>Why products stay separate:</strong> Kolkata&apos;s external
            COMET-LiCSAR check uses a different unwrapping grid (~100 m),
            descending vs ascending orbital geometry differs across tracks
            (Track 27A Delhi, Track 12A Kolkata, Track 34D Ahmedabad), and
            each B0 velocity field uses its own reference point. Compare coverage
            and validation without ranking absolute motion across cities.
          </span>
        </div>
      </section>

      {/* Side-by-Side Delhi B0 Multi-Area Comparison */}
      <section className="surface space-y-5 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Layers className="h-4 w-4 text-accent" />
              <h2>
                Compare Monitored Delhi NCR Hotspots, Districts &amp; Wards
              </h2>
            </div>
            <p className="mt-1 text-xs text-muted">
              Select up to 6 verified Delhi NCR boundaries from the{" "}
              <span className="font-mono">{raster.run_id}</span> release to
              compare median LOS speed, peak away rate, and 1σ uncertainty
              side-by-side.
            </p>
          </div>
          <button
            type="button"
            onClick={downloadComparisonCsv}
            disabled={comparedRows.length === 0}
            className="control"
          >
            <Download size={14} />
            <span>Download Comparison CSV</span>
          </button>
        </div>

        {comparedRows.length > 0 && (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Monitored Area</th>
                  <th>Category</th>
                  <th>Valid Pixels</th>
                  <th>Median LOS (mm/yr)</th>
                  <th>Peak Away (mm/yr)</th>
                  <th>1σ Uncertainty</th>
                  <th>Map Action</th>
                </tr>
              </thead>
              <tbody>
                {comparedRows.map((row) => (
                  <tr key={row.id}>
                    <td className="font-medium text-ink">
                      {row.name}
                      <div className="text-[11px] text-muted">{row.id}</div>
                    </td>
                    <td className="capitalize text-xs text-soft">{row.kind}</td>
                    <td className="font-mono text-xs">
                      {row.valid_px.toLocaleString("en-US")}
                    </td>
                    <td
                      className={`font-mono text-xs font-semibold ${
                        (row.median_vel_mmyr ?? 0) <= -3.8236
                          ? "text-danger"
                          : (row.median_vel_mmyr ?? 0) >= 3.8236
                            ? "text-ocean"
                            : "text-ink"
                      }`}
                    >
                      {row.median_vel_mmyr?.toFixed(2) ?? "—"}
                    </td>
                    <td className="font-mono text-xs text-soft">
                      {row.peak_neg_mmyr?.toFixed(2) ?? "—"}
                    </td>
                    <td className="font-mono text-xs text-muted">
                      ±{row.median_std_mmyr?.toFixed(2) ?? "—"} mm/yr
                    </td>
                    <td>
                      <div className="flex items-center gap-3">
                        <Link
                          href={`/deformation?q=${encodeURIComponent(row.id)}`}
                          className="inline-flex items-center gap-1 text-xs text-accent underline"
                        >
                          <MapPinned size={12} />
                          <span>Inspect</span>
                          <ArrowUpRight size={12} />
                        </Link>
                        <button
                          type="button"
                          onClick={() => toggleCompare(row.id)}
                          className="text-xs text-muted hover:text-danger"
                        >
                          Remove
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Filterable chip picker */}
        <div className="space-y-3 border-t border-ink/10 pt-4">
          <div className="flex flex-wrap items-center gap-2">
            {(
              [
                ["hotspot", "Hotspots"],
                ["district", "NCR Districts"],
                ["landmark", "Landmarks"],
                ["ward", "Municipal Wards"],
                ["all", "All Valid"],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                onClick={() => setKindFilter(k)}
                className={`rounded-full border px-3 py-1 text-xs transition-colors ${
                  kindFilter === k
                    ? "border-accent bg-accent/15 text-ink"
                    : "border-ink/15 text-soft hover:border-ink/30"
                }`}
              >
                {label}
              </button>
            ))}
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter area by name or ID..."
              aria-label="Filter comparable Delhi NCR areas"
              className="control ml-auto min-w-[210px] text-xs"
            />
          </div>

          <div className="flex flex-wrap gap-2">
            {filteredLocalities.map((row) => {
              const active = selectedIds.includes(row.id);
              return (
                <button
                  key={row.id}
                  type="button"
                  onClick={() => toggleCompare(row.id)}
                  className={`rounded-lg border px-2.5 py-1.5 text-left text-xs transition-colors ${
                    active
                      ? "border-accent bg-accent/15 text-ink"
                      : "border-ink/10 bg-canvas/50 text-soft hover:border-ink/25"
                  }`}
                >
                  <span className="font-medium">{row.name}</span>{" "}
                  <span className="font-mono text-[11px] text-muted">
                    {row.median_vel_mmyr !== null
                      ? `${row.median_vel_mmyr.toFixed(1)} mm/yr`
                      : "Masked"}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </section>

      <CaveatBlock compact />
    </div>
  );
}
