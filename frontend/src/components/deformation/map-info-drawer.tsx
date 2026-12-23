"use client";

import { useState } from "react";
import { Segments } from "@/components/ui/controls";
import { Eye, EyeOff, Layers } from "lucide-react";
import { releaseFor } from "@/lib/data/releases";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
import type { DeformationLayerState } from "@/components/deformation/deformation-map";
import { CopyChip } from "@/components/ui/copy-chip";
import { Eyebrow } from "@/components/ui/badge";
import { CaveatBlock } from "@/components/ui/caveat-block";
import { useReadingMode } from "@/lib/mode-context";
import { cn, formatNumber } from "@/lib/utils";

import type { SelectedAreaData } from "./area-inspector-panel";
export function MapInfoDrawer({
  area,
  city,
  rasterMeta,
  layers,
  onChangeLayers,
  basemapFallback,
}: {
  city: CityProfile;
  area: SelectedAreaData | null;
  rasterMeta: DelhiB0RasterMeta;
  layers: DeformationLayerState;
  onChangeLayers: (
    updater: (prev: DeformationLayerState) => DeformationLayerState,
  ) => void;
  basemapFallback: boolean;
}) {
  const { isAdvanced } = useReadingMode();
  const [tab, change] = useState<"Layers" | "Legend" | "Details">("Layers");
  const hasProduct = !!releaseFor(city.cityId);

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
    <aside className="layers-panel">
      <div className="p-3 border-b border-ink/10">
        <Segments
          label="Map information"
          value={hasProduct ? tab : "Details"}
          options={
            hasProduct
              ? (["Layers", "Legend", "Details"] as const)
              : (["Details"] as const)
          }
          change={change}
        />
      </div>
      <div
        key={city.cityId + tab}
        className="map-details"
        role="region"
        aria-label="Map controls"
        tabIndex={0}
      >
        <div hidden={hasProduct && tab !== "Details"}>
          {/* 1. City & Verified Product Basis */}
          <section className="px-4 py-4">
            <div className="flex items-center justify-between gap-2">
              <Eyebrow>
                {hasProduct ? "Released B0" : "Cross-city study"}
              </Eyebrow>
              <span className="rounded-md border border-ink/[0.1] bg-ink/[0.03] px-2 py-0.5 font-mono text-[11px] text-soft">
                {hasProduct
                  ? `GRADE ${rasterMeta.validation_grade}`
                  : "B0 DEFERRED"}
              </span>
            </div>
            <h2 className="mt-1.5 font-display text-lg font-bold tracking-tight text-ink">
              {city.name}
            </h2>
            <p className="mt-0.5 text-xs text-muted">{city.role}</p>

            <dl className="mt-3.5 divide-y divide-ink/[0.06] text-xs">
              <MetaRow label="Measurement Period">
                <span className="whitespace-nowrap font-mono text-[11px] text-ink">
                  {hasProduct
                    ? `${rasterMeta.epoch_start} → ${rasterMeta.epoch_end}`
                    : "Unavailable"}
                </span>
                <span className="ml-1.5 font-mono text-[11px] text-muted">
                  {hasProduct ? `(${rasterMeta.epoch_count})` : ""}
                </span>
              </MetaRow>
              <MetaRow label="Source CRS / Posting">
                <CopyChip
                  value={`EPSG:${city.utmEpsg}`}
                  display={
                    hasProduct
                      ? `EPSG:${city.utmEpsg} · ${rasterMeta.posting_m.toFixed(1)} m`
                      : `EPSG:${city.utmEpsg}`
                  }
                />
              </MetaRow>
              <MetaRow label="Satellite Pass">
                <span className="font-mono text-[11px] text-ink">
                  {city.trackLabel}
                </span>
              </MetaRow>
              {hasProduct && (
                <>
                  <MetaRow label="Valid Coverage">
                    <span className="font-mono text-[11px] text-accent">
                      {formatNumber(rasterMeta.summary_stats.valid_pixel_count)}{" "}
                      px ({rasterMeta.summary_stats.coverage_pct}%)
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

            <p className="mt-3 border-l-2 border-accent/50 pl-3 text-[11px] leading-relaxed text-soft">
              {city.status}
            </p>
          </section>

          {!hasProduct && (
            <div className="px-5 pb-4 text-sm">
              <p>{city.publishedLiterature.citation}</p>
              <p className="text-muted mt-2">
                {city.publishedLiterature.reportedRate}
              </p>
            </div>
          )}
        </div>
        {/* 2. Authoritative Map Legend */}
        {hasProduct && tab === "Legend" && (
          <section className="space-y-4 px-4 py-4">
            <div>
              <h3 className="text-xs font-semibold text-ink">
                Ground Movement Rate along Radar Beam (LOS, mm/yr)
              </h3>
              <p className="mt-1 text-[11px] leading-relaxed text-muted">
                <strong className="font-medium text-ink">Negative (-)</strong>{" "}
                means moving away from the satellite (consistent with sinking);{" "}
                <strong className="font-medium text-ink">Positive (+)</strong>{" "}
                means moving toward it. Single-track LOS velocity is not
                automatically equivalent to vertical ground movement.
              </p>
            </div>

            <div className="space-y-1.5">
              {rasterMeta.velocity_bins.map((b) => (
                <div
                  key={b.id}
                  className={cn(
                    "flex items-center justify-between gap-2 rounded-lg px-2 py-1 text-[11px]",
                    b.isNoiseFloor && "border border-ink/[0.12] bg-canvas",
                  )}
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <span
                      className="h-3 w-3 shrink-0 rounded-sm border border-ink/20"
                      style={{ backgroundColor: b.hex }}
                    />
                    <span className="truncate font-mono text-ink">
                      {isAdvanced ? b.label : `${b.label}`}
                    </span>
                  </div>
                  <span className="shrink-0 font-mono text-[11px] text-muted tabular-nums">
                    {b.isNoiseFloor
                      ? "Noise floor"
                      : isAdvanced
                        ? `${formatNumber(b.pixelCount)} px`
                        : (basicBinLabels[b.id] ??
                          b.plainLabel.split("(")[0].trim())}
                  </span>
                </div>
              ))}
            </div>

            <div className="rounded-xl border border-accent/25 bg-raised/70 px-3 py-2 text-[11px] leading-relaxed text-amber">
              <strong className="font-semibold text-ink">
                Noise floor: ±{rasterMeta.sigma_stable_mmyr.toFixed(2)} mm/yr.
              </strong>{" "}
              Movement smaller than about{" "}
              <span className="font-mono">
                {rasterMeta.sigma_stable_mmyr.toFixed(1)} mm/yr
              </span>{" "}
              is within this map&apos;s stable-ground noise. Median fit
              uncertainty is{" "}
              <span className="font-mono">
                ±{rasterMeta.summary_stats.velocity_std_median_mmyr} mm/yr
              </span>
              .
            </div>

            {layers.uncertainty && (
              <div className="space-y-1.5 border-t border-ink/[0.07] pt-3">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-semibold text-ink">
                    Uncertainty Layer Active (1σ, mm/yr)
                  </span>
                  <span className="text-[11px] text-accent">
                    Velocity dimmed
                  </span>
                </div>
                {rasterMeta.uncertainty_bins.map((u) => (
                  <div
                    key={u.id}
                    className="flex items-center justify-between gap-2 text-[11px]"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-sm"
                        style={{ backgroundColor: u.hex }}
                      />
                      <span className="font-mono text-soft">{u.label}</span>
                    </div>
                    <span className="font-mono text-[11px] text-muted">
                      {u.plainLabel}
                    </span>
                  </div>
                ))}
              </div>
            )}

            {rasterMeta.overlay_urls.hotspotsGeojson ? (
              <div className="space-y-1.5 border-t border-ink/[0.07] pt-3 text-[11px]">
                <div className="font-medium text-ink">
                  Derived LOS Hotspot Outlines (Click on map)
                </div>
                <div className="flex items-center justify-between text-soft">
                  <span className="flex items-center gap-2">
                    <span className="h-2.5 w-4 rounded-sm border-2 border-danger" />
                    Negative LOS (&lt; -
                    {rasterMeta.hotspot_rule.threshold_mmyr.toFixed(2)} mm/yr)
                  </span>
                  <span className="font-mono text-danger">
                    {rasterMeta.hotspot_rule.subsidence_cluster_count} polygons
                  </span>
                </div>
                <div className="flex items-center justify-between text-soft">
                  <span className="flex items-center gap-2">
                    <span className="h-2.5 w-4 rounded-sm border-2 border-ocean" />
                    Positive LOS (&gt; +
                    {rasterMeta.hotspot_rule.threshold_mmyr.toFixed(2)} mm/yr)
                  </span>
                  <span className="font-mono text-ocean">
                    {rasterMeta.hotspot_rule.uplift_cluster_count} polygons
                  </span>
                </div>
                <p className="text-[11px] leading-relaxed text-muted">
                  Rule: |v| &gt; {rasterMeta.hotspot_rule.threshold_mmyr} mm/yr
                  ({rasterMeta.hotspot_rule.threshold_basis}), quality mask
                  applied, 8-connected clusters ≥{" "}
                  {rasterMeta.hotspot_rule.min_cluster_pixels} valid pixels (
                  {rasterMeta.hotspot_rule.min_cluster_area_km2} km²).
                </p>
              </div>
            ) : (
              <p>No archived outlines. Use Clusters to inspect this release.</p>
            )}
          </section>
        )}

        <div hidden={hasProduct && tab !== "Layers"}>
          {/* 3. Visual Hierarchy Layer Toggles */}
          <section className="px-4 py-4">
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-1.5 text-xs font-semibold text-ink">
                <Layers className="h-3.5 w-3.5 text-accent" />
                Map Layers
              </h3>
              <span className="font-mono text-[11px] text-muted">
                {basemapFallback ? "Grid fallback" : "Basemap"}
              </span>
            </div>

            <div className="mt-3 space-y-1.5">
              <LayerRow
                label={isAdvanced ? "B0 LOS Velocity" : "Ground Movement Rate"}
                checked={layers.velocity}
                disabled={!hasProduct}
                onToggle={() =>
                  onChangeLayers((p) => ({
                    ...p,
                    velocity: !p.velocity,
                    uncertainty: false,
                    temporalCoherence: false,
                    mask: false,
                  }))
                }
              />
              <LayerRow
                label={
                  isAdvanced
                    ? "Velocity Uncertainty (1σ mm/yr)"
                    : "Measurement uncertainty (1σ)"
                }
                checked={layers.uncertainty}
                disabled={!hasProduct}
                onToggle={() =>
                  onChangeLayers((p) => ({
                    ...p,
                    velocity: p.uncertainty,
                    uncertainty: !p.uncertainty,
                    temporalCoherence: false,
                    mask: false,
                  }))
                }
              />
              {isAdvanced && (
                <>
                  <LayerRow
                    label="Temporal Coherence (≤0.70–1)"
                    checked={layers.temporalCoherence}
                    disabled={!hasProduct}
                    onToggle={() =>
                      onChangeLayers((p) => ({
                        ...p,
                        velocity: p.temporalCoherence,
                        uncertainty: false,
                        temporalCoherence: !p.temporalCoherence,
                        mask: false,
                      }))
                    }
                  />
                  <LayerRow
                    label="Valid Pixel Quality Mask"
                    checked={layers.mask}
                    disabled={!hasProduct}
                    onToggle={() =>
                      onChangeLayers((p) => ({
                        ...p,
                        velocity: p.mask,
                        uncertainty: false,
                        temporalCoherence: false,
                        mask: !p.mask,
                      }))
                    }
                  />
                </>
              )}
              {city.cityId === "delhi_ncr" && (
                <>
                  <LayerRow
                    label={
                      isAdvanced
                        ? "NCR District Boundaries (ODbL-1.0)"
                        : "NCR District Boundaries"
                    }
                    checked={layers.districts}
                    disabled={!hasProduct}
                    onToggle={() =>
                      onChangeLayers((p) => ({ ...p, districts: !p.districts }))
                    }
                  />
                  {isAdvanced && (
                    <LayerRow
                      label="Delhi Municipal Wards (CC-BY-SA)"
                      note="Off default"
                      checked={layers.wards}
                      disabled={!hasProduct}
                      onToggle={() =>
                        onChangeLayers((p) => ({ ...p, wards: !p.wards }))
                      }
                    />
                  )}
                  <LayerRow
                    label={
                      isAdvanced
                        ? "Metro & Rail Corridors (OSM Screening)"
                        : "Metro & Rail Lines (Context)"
                    }
                    note="Off default"
                    checked={layers.transitCorridors}
                    disabled={!hasProduct}
                    onToggle={() =>
                      onChangeLayers((p) => ({
                        ...p,
                        transitCorridors: !p.transitCorridors,
                      }))
                    }
                  />
                </>
              )}
              <LayerRow
                label={
                  isAdvanced
                    ? "Derived LOS Hotspot Outlines"
                    : "Observed Hotspot Zones"
                }
                checked={layers.hotspots}
                disabled={
                  !hasProduct || !rasterMeta.overlay_urls.hotspotsGeojson
                }
                onToggle={() =>
                  onChangeLayers((p) => ({ ...p, hotspots: !p.hotspots }))
                }
              />
              {hasProduct && !rasterMeta.overlay_urls.hotspotsGeojson && (
                <p className="px-2 text-xs text-muted">
                  No archived outlines. Use Clusters for an exploratory
                  native-pixel analysis.
                </p>
              )}
              <LayerRow
                label={
                  isAdvanced
                    ? "Locked Reference Point"
                    : "Zero-Motion Reference Anchor"
                }
                checked={layers.referencePoint}
                disabled={!hasProduct}
                onToggle={() =>
                  onChangeLayers((p) => ({
                    ...p,
                    referencePoint: !p.referencePoint,
                  }))
                }
              />
              {isAdvanced && (
                <>
                  <LayerRow
                    label="Study Evaluation Box (AOI)"
                    checked={layers.aoi}
                    onToggle={() =>
                      onChangeLayers((p) => ({ ...p, aoi: !p.aoi }))
                    }
                  />
                  <LayerRow
                    label="Published studies"
                    note="Off default"
                    checked={layers.literatureAnchors}
                    onToggle={() =>
                      onChangeLayers((p) => ({
                        ...p,
                        literatureAnchors: !p.literatureAnchors,
                      }))
                    }
                  />
                </>
              )}
            </div>

            <div className="mt-4">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-muted">Raster Layer Opacity</span>
                <span className="font-mono text-ink tabular-nums">
                  {Math.round(layers.opacity * 100)}%
                </span>
              </div>
              <input
                disabled={!hasProduct}
                aria-label="Raster layer opacity"
                type="range"
                min={0}
                max={100}
                value={Math.round(layers.opacity * 100)}
                onChange={(e) => {
                  const next = Number(e.target.value) / 100;
                  onChangeLayers((p) => ({ ...p, opacity: next }));
                }}
                className="mt-1.5 w-full accent-accent"
              />
            </div>
          </section>

          {hasProduct && (
            <section className="border-t border-ink/10 p-4">
              <p className="kicker mb-2">Archived area</p>
              {area ? (
                <>
                  <p className="font-medium text-sm mb-2">{area.title}</p>
                  {area.medianVelMmyr !== null ? (
                    <>
                      <div className="text-lg font-semibold">
                        {area.medianVelMmyr.toFixed(2)}{" "}
                        <small className="text-muted text-xs font-normal">
                          mm/yr · median LOS
                        </small>
                      </div>
                      <p className="my-2 text-muted">
                        {area.validPx.toLocaleString("en-US")} valid pixels ·{" "}
                        {area.medianVelMmyr < 0
                          ? "Away from satellite"
                          : area.medianVelMmyr > 0
                            ? "Toward satellite"
                            : "Zero median rate"}
                      </p>
                    </>
                  ) : (
                    <p className="text-muted">No measurement available</p>
                  )}
                  {city.cityId === "delhi_ncr" ? (
                    <a
                      href="#area-inspector"
                      className="text-accent inline-block mt-2"
                    >
                      Inspect area ↓
                    </a>
                  ) : area.seriesMeanMm ? (
                    <p className="mt-2 text-muted">
                      Open History for this block’s displacement series.
                    </p>
                  ) : null}
                </>
              ) : (
                <span>Select a location on the map.</span>
              )}
            </section>
          )}
        </div>
        <div hidden={city.cityId !== "delhi_ncr" || tab !== "Details"}>
          {/* 4. Downloads, Attribution & Fixed Caveats */}
          <section className="space-y-3 px-4 py-4">
            <div className="space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink">
                Verified Downloads
              </div>
              <div className="flex flex-wrap gap-2">
                <a
                  href="/downloads/dhara_drishti_delhi_ncr_brief.pdf"
                  download
                  className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3 py-1.5 text-[11px] font-semibold text-canvas transition-colors hover:bg-accent"
                >
                  Regional Brief (PDF)
                </a>
                <a
                  href="/downloads/delhi_b0_hotspot_clusters.csv"
                  download
                  className="inline-flex items-center gap-1.5 rounded-lg border border-ink/[0.14] bg-canvas px-3 py-1.5 text-[11px] text-ink transition-colors hover:border-accent"
                >
                  Hotspots CSV
                </a>
                {isAdvanced && (
                  <>
                    <a
                      href="/downloads/delhi_b0_grid_700m.csv"
                      download
                      className="inline-flex items-center gap-1.5 rounded-lg border border-ink/[0.14] bg-canvas px-3 py-1.5 text-[11px] text-ink transition-colors hover:border-accent"
                    >
                      700m Grid CSV
                    </a>
                    <a
                      href={rasterMeta.release_assets[0]?.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-lg border border-ink/[0.14] bg-canvas px-3 py-1.5 text-[11px] text-accent transition-colors hover:border-accent"
                    >
                      Velocity GeoTIFF
                    </a>
                  </>
                )}
              </div>
            </div>

            <CaveatBlock compact />
            <p className="text-[11px] leading-relaxed text-muted">
              Boundaries: geoBoundaries IND ADM2 (ODbL-1.0) &amp; DataMeet Delhi
              Wards (CC-BY-SA-2.5-IN). Transit &amp; rail corridors:
              OpenStreetMap contributors via QLever (ODbL-1.0). Rainfall:
              Open-Meteo / Copernicus ERA5 (CC-BY-4.0). Imagery: Copernicus
              Sentinel-1 (ESA). Overlay uses{" "}
              <span className="font-mono">EPSG:4326</span> nearest-neighbor
              resampling directly from{" "}
              <span className="font-mono">velocity_los_mmyr.tif</span>.
            </p>
          </section>
        </div>
      </div>
    </aside>
  );
}

function MetaRow({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-3 py-2">
      <dt className="text-muted">{label}</dt>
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
            ? "border-ink/[0.1] bg-ink/[0.06] text-ink"
            : "border-transparent text-muted hover:bg-ink/[0.03] hover:text-ink",
      )}
    >
      <span className="flex min-w-0 items-center gap-2.5">
        {checked && !disabled ? (
          <Eye className="h-3.5 w-3.5 shrink-0 text-accent" />
        ) : (
          <EyeOff className="h-3.5 w-3.5 shrink-0 text-muted" />
        )}
        <span className="truncate text-xs">{label}</span>
      </span>
      <span className="flex shrink-0 items-center gap-2">
        {note && (
          <span className="font-mono text-[11px] text-muted">{note}</span>
        )}
        <span
          className={cn(
            "inline-flex h-4 w-7 items-center rounded-lg p-0.5 transition-colors",
            checked && !disabled ? "bg-accent" : "bg-ink/[0.12]",
          )}
        >
          <span
            className={cn(
              "h-3 w-3 rounded-lg bg-canvas transition-transform",
              checked && !disabled ? "translate-x-3" : "translate-x-0",
            )}
          />
        </span>
      </span>
    </button>
  );
}
