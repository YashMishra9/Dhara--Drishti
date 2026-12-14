"use client";

import { Eye, EyeOff, Layers } from "lucide-react";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
import type { DeformationLayerState } from "@/components/deformation/deformation-map";
import { CopyChip } from "@/components/ui/copy-chip";
import { Eyebrow } from "@/components/ui/badge";
import { CaveatBlock } from "@/components/ui/caveat-block";
import { useReadingMode } from "@/lib/mode-context";
import { cn, formatNumber } from "@/lib/utils";

export function MapInfoDrawer({
  city,
  rasterMeta,
  layers,
  onChangeLayers,
  basemapFallback,
}: {
  city: CityProfile;
  rasterMeta: DelhiB0RasterMeta;
  layers: DeformationLayerState;
  onChangeLayers: (updater: (prev: DeformationLayerState) => DeformationLayerState) => void;
  basemapFallback: boolean;
}) {
  const { isAdvanced } = useReadingMode();
  const isDelhi = city.cityId === "delhi_ncr";

  const basicBinLabels: Record<string, string> = {
    neg_severe: "Fast away",
    neg_hotspot: "Strong away",
    neg_moderate: "Mild away",
    noise_floor: "Noise floor",
    pos_moderate: "Mild toward",
    pos_hotspot: "Strong toward",
    pos_high: "Fast toward",
  };

  return (
    <aside className="flex h-full w-full flex-col divide-y divide-white/[0.08] bg-[#181916] pb-24 text-xs lg:w-[404px] lg:overflow-y-auto">
      {/* 1. City & Verified Product Basis */}
      <section className="px-6 py-5">
        <div className="flex items-center justify-between gap-2">
          <Eyebrow>{isDelhi ? "Active Pilot Site" : "Queued Transfer City"}</Eyebrow>
          <span className="rounded-md border border-white/[0.1] bg-white/[0.03] px-2 py-0.5 font-mono text-[10px] text-[#b7b9b2]">
            {isDelhi ? `GRADE ${rasterMeta.validation_grade}` : "PH-08 QUEUED"}
          </span>
        </div>
        <h2 className="mt-1.5 font-display text-lg font-bold tracking-tight text-white">
          {city.name}
        </h2>
        <p className="mt-0.5 text-xs text-[#9a9c93]">{city.role}</p>

        <dl className="mt-3.5 divide-y divide-white/[0.06] text-xs">
          <MetaRow label="Measurement Period">
            <span className="whitespace-nowrap font-mono text-[11px] text-[#e5e6df]">
              {isDelhi
                ? `${rasterMeta.epoch_start} → ${rasterMeta.epoch_end}`
                : "2021-01-01 → 2022-12-31"}
            </span>
            <span className="ml-1.5 font-mono text-[10px] text-[#8e9088]">
              {isDelhi ? `(${rasterMeta.epoch_count})` : "(Queued)"}
            </span>
          </MetaRow>
          <MetaRow label="Source CRS / Posting">
            <CopyChip
              value={`EPSG:${city.utmEpsg}`}
              display={`EPSG:${city.utmEpsg} · ${rasterMeta.posting_m.toFixed(1)} m`}
            />
          </MetaRow>
          <MetaRow label="Satellite Pass">
            <span className="font-mono text-[11px] text-[#e5e6df]">{city.trackLabel}</span>
          </MetaRow>
          {isDelhi && (
            <>
              <MetaRow label="Valid Coverage">
                <span className="font-mono text-[11px] text-[#6ed491]">
                  {formatNumber(rasterMeta.summary_stats.valid_pixel_count)} px (
                  {rasterMeta.summary_stats.coverage_pct}%)
                </span>
              </MetaRow>
              <MetaRow label="Reference Point">
                <CopyChip
                  value={`${rasterMeta.reference_latlon[0]}, ${rasterMeta.reference_latlon[1]}`}
                />
              </MetaRow>
            </>
          )}
        </dl>

        <p className="mt-3 border-l-2 border-[#f5c527]/50 pl-3 text-[11px] leading-relaxed text-[#b7b9b2]">
          {city.status}
        </p>
      </section>

      {/* 2. Authoritative Map Legend */}
      {isDelhi && (
        <section className="space-y-4 px-6 py-5">
          <div>
            <h3 className="text-xs font-semibold text-white">
              Ground Movement Rate along Radar Beam (LOS, mm/yr)
            </h3>
            <p className="mt-1 text-[11px] leading-relaxed text-[#9a9c93]">
              <strong className="font-medium text-white">Negative (-)</strong> means moving away
              from the satellite (consistent with sinking);{" "}
              <strong className="font-medium text-white">Positive (+)</strong> means moving toward
              it. Single-track LOS velocity is not automatically equivalent to vertical ground
              movement.
            </p>
          </div>

          <div className="space-y-1.5">
            {rasterMeta.velocity_bins.map((b) => (
              <div
                key={b.id}
                className={cn(
                  "flex items-center justify-between gap-2 rounded-lg px-2 py-1 text-[11px]",
                  b.isNoiseFloor && "border border-white/[0.12] bg-[#131412]"
                )}
              >
                <div className="flex min-w-0 items-center gap-2">
                  <span
                    className="h-3 w-3 shrink-0 rounded-sm border border-white/20"
                    style={{ backgroundColor: b.hex }}
                  />
                  <span className="truncate font-mono text-[#e5e6df]">
                    {isAdvanced ? b.label : `${b.label}`}
                  </span>
                </div>
                <span className="shrink-0 font-mono text-[10px] text-[#8e9088] tabular-nums">
                  {b.isNoiseFloor
                    ? "Noise floor"
                    : isAdvanced
                    ? `${formatNumber(b.pixelCount)} px`
                    : basicBinLabels[b.id] ?? b.plainLabel.split("(")[0].trim()}
                </span>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-[#f5c527]/25 bg-[#242012]/70 px-3 py-2 text-[11px] leading-relaxed text-[#efe3b6]">
            <strong className="font-semibold text-white">
              Noise floor: ±{rasterMeta.sigma_stable_mmyr.toFixed(2)} mm/yr.
            </strong>{" "}
            Movement smaller than about <span className="font-mono">3.8 mm/yr</span> is within
            this map&apos;s stable-ground noise. Median fit uncertainty is{" "}
            <span className="font-mono">
              ±{rasterMeta.summary_stats.velocity_std_median_mmyr} mm/yr
            </span>
            .
          </div>

          {layers.uncertainty && (
            <div className="space-y-1.5 border-t border-white/[0.07] pt-3">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold text-white">
                  Uncertainty Layer Active (1σ, mm/yr)
                </span>
                <span className="text-[10px] text-[#f5c527]">Velocity dimmed</span>
              </div>
              {rasterMeta.uncertainty_bins.map((u) => (
                <div key={u.id} className="flex items-center justify-between gap-2 text-[11px]">
                  <div className="flex items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-sm"
                      style={{ backgroundColor: u.hex }}
                    />
                    <span className="font-mono text-[#d6d8cf]">{u.label}</span>
                  </div>
                  <span className="font-mono text-[10px] text-[#8e9088]">{u.plainLabel}</span>
                </div>
              ))}
            </div>
          )}

          <div className="space-y-1.5 border-t border-white/[0.07] pt-3 text-[11px]">
            <div className="font-medium text-white">Derived LOS Hotspot Outlines (Click on map)</div>
            <div className="flex items-center justify-between text-[#b7b9b2]">
              <span className="flex items-center gap-2">
                <span className="h-2.5 w-4 rounded-sm border-2 border-[#f87171]" />
                Negative LOS (&lt; -11.47 mm/yr)
              </span>
              <span className="font-mono text-[#f87171]">
                {rasterMeta.hotspot_rule.subsidence_cluster_count} polygons
              </span>
            </div>
            <div className="flex items-center justify-between text-[#b7b9b2]">
              <span className="flex items-center gap-2">
                <span className="h-2.5 w-4 rounded-sm border-2 border-[#38bdf8]" />
                Positive LOS (&gt; +11.47 mm/yr)
              </span>
              <span className="font-mono text-[#38bdf8]">
                {rasterMeta.hotspot_rule.uplift_cluster_count} polygons
              </span>
            </div>
            <p className="text-[10px] leading-relaxed text-[#8e9088]">
              Rule: |v| &gt; {rasterMeta.hotspot_rule.threshold_mmyr} mm/yr (3× noise floor),
              quality mask applied, 8-connected clusters ≥{" "}
              {rasterMeta.hotspot_rule.min_cluster_pixels} valid pixels (
              {rasterMeta.hotspot_rule.min_cluster_area_km2} km²).
            </p>
          </div>
        </section>
      )}

      {/* 3. Visual Hierarchy Layer Toggles */}
      <section className="px-6 py-5">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold text-white">
            <Layers className="h-3.5 w-3.5 text-[#f5c527]" />
            Map Layers
          </h3>
          <span className="font-mono text-[10px] text-[#7e8078]">
            {basemapFallback ? "Grid fallback" : "Street & Terrain"}
          </span>
        </div>

        <div className="mt-3 space-y-1.5">
          <div className="flex items-center justify-between rounded-full bg-white/[0.07] px-3 py-1.5 text-xs text-white">
            <span className="flex items-center gap-2">
              <Eye className="h-3.5 w-3.5 text-[#f5c527]" />
              <span>{isAdvanced ? "B0 LOS Velocity (Base Layer)" : "Ground Movement Rate (Base)"}</span>
            </span>
            <span className="font-mono text-[10px] text-[#6ed491]">Primary</span>
          </div>
          <LayerRow
            label={
              isAdvanced
                ? "Velocity Uncertainty (1σ mm/yr)"
                : "Measurement Reliability (±1σ)"
            }
            checked={layers.uncertainty}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, uncertainty: !p.uncertainty }))}
          />
          {isAdvanced && (
            <>
              <LayerRow
                label="Temporal Coherence (≥ 0.70)"
                checked={layers.temporalCoherence}
                disabled={!isDelhi}
                onToggle={() =>
                  onChangeLayers((p) => ({ ...p, temporalCoherence: !p.temporalCoherence }))
                }
              />
              <LayerRow
                label="Valid Pixel Quality Mask"
                checked={layers.mask}
                disabled={!isDelhi}
                onToggle={() => onChangeLayers((p) => ({ ...p, mask: !p.mask }))}
              />
            </>
          )}
          <LayerRow
            label={isAdvanced ? "NCR District Boundaries (ODbL-1.0)" : "NCR District Boundaries"}
            checked={layers.districts}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, districts: !p.districts }))}
          />
          {isAdvanced && (
            <LayerRow
              label="Delhi Municipal Wards (CC-BY-SA)"
              note="Off default"
              checked={layers.wards}
              disabled={!isDelhi}
              onToggle={() => onChangeLayers((p) => ({ ...p, wards: !p.wards }))}
            />
          )}
          <LayerRow
            label={
              isAdvanced
                ? "Derived LOS Hotspot Outlines"
                : "Observed Hotspot Zones"
            }
            checked={layers.hotspots}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, hotspots: !p.hotspots }))}
          />
          <LayerRow
            label={isAdvanced ? "Locked Reference Point" : "Zero-Motion Reference Anchor"}
            checked={layers.referencePoint}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, referencePoint: !p.referencePoint }))}
          />
          {isAdvanced && (
            <>
              <LayerRow
                label="Study Evaluation Box (AOI)"
                checked={layers.aoi}
                onToggle={() => onChangeLayers((p) => ({ ...p, aoi: !p.aoi }))}
              />
              <LayerRow
                label="Published Studies / DELH GNSS"
                note="Off default"
                checked={layers.literatureAnchors}
                onToggle={() =>
                  onChangeLayers((p) => ({ ...p, literatureAnchors: !p.literatureAnchors }))
                }
              />
            </>
          )}
        </div>

        <div className="mt-4">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-[#9a9c93]">Raster Layer Opacity</span>
            <span className="font-mono text-white tabular-nums">
              {Math.round(layers.opacity * 100)}%
            </span>
          </div>
          <input
            aria-label="Raster layer opacity"
            type="range"
            min={20}
            max={100}
            value={Math.round(layers.opacity * 100)}
            onChange={(e) => {
              const next = Number(e.target.value) / 100;
              onChangeLayers((p) => ({ ...p, opacity: next }));
            }}
            className="mt-1.5 w-full accent-[#f5c527]"
          />
        </div>
      </section>

      {/* 4. Downloads, Attribution & Fixed Caveats */}
      <section className="space-y-3 px-6 py-5">
        <div className="space-y-2">
          <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-white">
            Verified Downloads
          </div>
          <div className="flex flex-wrap gap-2">
            <a
              href="/downloads/dhara_drishti_delhi_ncr_brief.pdf"
              download
              className="inline-flex items-center gap-1.5 rounded-full bg-[#f5c527] px-3 py-1.5 text-[11px] font-semibold text-[#121311] transition-colors hover:bg-[#ffd647]"
            >
              Regional Brief (PDF)
            </a>
            <a
              href="/downloads/delhi_b0_hotspot_clusters.csv"
              download
              className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.14] bg-[#141512] px-3 py-1.5 text-[11px] text-white transition-colors hover:border-[#f5c527]"
            >
              Hotspots CSV
            </a>
            {isAdvanced && (
              <>
                <a
                  href="/downloads/delhi_b0_grid_700m.csv"
                  download
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.14] bg-[#141512] px-3 py-1.5 text-[11px] text-white transition-colors hover:border-[#f5c527]"
                >
                  700m Grid CSV
                </a>
                <a
                  href={rasterMeta.release_assets[0]?.url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.14] bg-[#141512] px-3 py-1.5 text-[11px] text-[#6ed491] transition-colors hover:border-[#f5c527]"
                >
                  Velocity GeoTIFF
                </a>
              </>
            )}
          </div>
        </div>

        <CaveatBlock compact />
        <p className="text-[10px] leading-relaxed text-[#7e8078]">
          Boundaries: geoBoundaries IND ADM2 (ODbL-1.0) &amp; DataMeet Delhi Wards
          (CC-BY-SA-2.5-IN). Imagery: Copernicus Sentinel-1 (ESA). Overlay uses{" "}
          <span className="font-mono">EPSG:4326</span> nearest-neighbor resampling directly from{" "}
          <span className="font-mono">velocity_los_mmyr.tif</span>.
        </p>
      </section>
    </aside>
  );
}

function MetaRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 py-2">
      <dt className="text-[#8e9088]">{label}</dt>
      <dd className="text-right">{children}</dd>
    </div>
  );
}

function LayerRow({
  label,
  note,
  checked,
  disabled,
  onToggle,
}: {
  label: string;
  note?: string;
  checked: boolean;
  disabled?: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={checked}
      disabled={disabled}
      onClick={onToggle}
      className={cn(
        "flex w-full items-center justify-between gap-2.5 rounded-xl border px-3 py-2 text-left transition-colors",
        disabled
          ? "cursor-not-allowed border-transparent opacity-35"
          : checked
          ? "border-white/[0.1] bg-white/[0.06] text-white"
          : "border-transparent text-[#8e9088] hover:bg-white/[0.03] hover:text-white"
      )}
    >
      <span className="flex min-w-0 items-center gap-2.5">
        {checked && !disabled ? (
          <Eye className="h-3.5 w-3.5 shrink-0 text-[#f5c527]" />
        ) : (
          <EyeOff className="h-3.5 w-3.5 shrink-0 text-[#5e6058]" />
        )}
        <span className="truncate text-xs">{label}</span>
      </span>
      <span className="flex shrink-0 items-center gap-2">
        {note && <span className="font-mono text-[10px] text-[#7e8078]">{note}</span>}
        <span
          className={cn(
            "inline-flex h-4 w-7 items-center rounded-full p-0.5 transition-colors",
            checked && !disabled ? "bg-[#f5c527]" : "bg-white/[0.12]"
          )}
        >
          <span
            className={cn(
              "h-3 w-3 rounded-full bg-[#121311] transition-transform",
              checked && !disabled ? "translate-x-3" : "translate-x-0"
            )}
          />
        </span>
      </span>
    </button>
  );
}
