"use client";

import { Eye, EyeOff } from "lucide-react";
import type { CityProfile, Ph04BaselineState } from "@/lib/data/types";
import type { DeformationLayerState } from "@/components/deformation/deformation-map";
import { CopyChip } from "@/components/ui/copy-chip";
import { Eyebrow, SubtleNote } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export function MapInfoDrawer({
  city,
  ph04,
  layers,
  onChangeLayers,
  basemapFallback,
}: {
  city: CityProfile;
  ph04: Ph04BaselineState;
  layers: DeformationLayerState;
  onChangeLayers: (updater: (prev: DeformationLayerState) => DeformationLayerState) => void;
  basemapFallback: boolean;
}) {
  const isDelhi = city.cityId === "delhi_ncr";

  return (
    <aside className="flex h-full w-full flex-col divide-y divide-white/[0.08] bg-[#191a17] text-xs lg:w-[368px] lg:overflow-y-auto">
      {/* 1. City & Map Overview */}
      <section className="px-6 py-6">
        <div className="flex items-center justify-between gap-2">
          <Eyebrow>{isDelhi ? "Active Study City" : "Next Transfer City"}</Eyebrow>
          <span className="font-mono text-[10px] text-[#8e9088]">
            {isDelhi ? "PH-04 PILOT" : "PH-08 QUEUED"}
          </span>
        </div>
        <h2 className="mt-1.5 font-display text-lg font-extrabold uppercase tracking-tight text-white">
          {city.name}
        </h2>
        <p className="mt-1 text-xs text-[#9a9c93]">{city.role}</p>

        <dl className="mt-4 divide-y divide-white/[0.06] text-xs">
          <MetaRow label="Map Coordinate Grid (CRS)">
            <CopyChip value={`EPSG:${city.utmEpsg}`} />
          </MetaRow>
          <MetaRow label="Area Covered (Lon/Lat)">
            <span className="font-mono text-[11px] text-[#e5e6df]">
              [{city.aoiBounds.join(", ")}]
            </span>
          </MetaRow>
          <MetaRow label="Satellite Pass">
            <span className="font-mono text-[11px] text-[#e5e6df]">{city.trackLabel}</span>
          </MetaRow>
          <MetaRow label="Measurement Units">
            <span className="font-mono text-[11px] text-[#f5c527]">mm/yr · Radar Beam (LOS)</span>
          </MetaRow>
          {isDelhi && (
            <MetaRow label="Comparison Location">
              <CopyChip value={`${ph04.referenceLatLon[0]}, ${ph04.referenceLatLon[1]}`} />
            </MetaRow>
          )}
        </dl>

        <p className="mt-4 border-l-2 border-[#f5c527]/50 pl-3 text-[11px] leading-relaxed text-[#b7b9b2]">
          {city.status}
        </p>

        <div className="mt-3 space-y-1.5 rounded-xl border border-white/[0.07] bg-[#141512] px-3 py-2.5 text-[11px] leading-relaxed text-[#9a9c93]">
          <p>
            <strong className="font-medium text-white">Reading positive vs. negative values:</strong>{" "}
            Measured along the satellite&apos;s angled beam (<strong>Line-of-Sight</strong>).{" "}
            <span className="text-[#e25b4b]">Negative (mm/yr)</span> means ground moved away from
            the satellite (consistent with sinking);{" "}
            <span className="text-[#b5ea32]">positive</span> means toward it (uplift).
          </p>
          <p>
            <strong className="font-medium text-white">Rate vs. Total Movement:</strong> Maps report{" "}
            <em>yearly average speed</em> (mm/year) rather than total cumulative drop from day one.
          </p>
        </div>
      </section>

      {/* 2. Map Layer Controls & Transparency */}
      <section className="px-6 py-5">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold text-white">Map Layers</h3>
          <span className="font-mono text-[10px] text-[#7e8078]">
            {basemapFallback ? "Grid fallback" : "Street & Terrain Base"}
          </span>
        </div>

        <div className="mt-3 space-y-1.5">
          <LayerRow
            label="Coherence (Signal Consistency)"
            checked={layers.coherence}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, coherence: !p.coherence }))}
          />
          <LayerRow
            label="Usable Pixel Area Mask"
            checked={layers.mask}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, mask: !p.mask }))}
          />
          <LayerRow
            label="Alignment Check Points (236)"
            checked={layers.qcGrid}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, qcGrid: !p.qcGrid }))}
          />
          <LayerRow
            label="Monitored City Boundary"
            checked={layers.aoi}
            onToggle={() => onChangeLayers((p) => ({ ...p, aoi: !p.aoi }))}
          />
          <LayerRow
            label="Comparison Point & Study Zones"
            checked={layers.anchors}
            onToggle={() => onChangeLayers((p) => ({ ...p, anchors: !p.anchors }))}
          />
          <LayerRow
            label="Sample Movement Overlay"
            note="Demo"
            checked={layers.demoVelocity}
            disabled={!isDelhi}
            onToggle={() => onChangeLayers((p) => ({ ...p, demoVelocity: !p.demoVelocity }))}
          />
        </div>

        <div className="mt-4">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-[#9a9c93]">Layer Transparency (Opacity)</span>
            <span className="font-mono text-white tabular-nums">
              {Math.round(layers.opacity * 100)}%
            </span>
          </div>
          <input
            aria-label="Raster layer opacity"
            type="range"
            min={15}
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

      {/* 3. Map Legend */}
      <section className="px-6 py-4">
        <h3 className="text-xs font-semibold text-white">Map Key / Legend</h3>
        <div className="mt-2.5 space-y-2 text-[11px] text-[#b7b9b2]">
          <div className="flex items-center justify-between gap-2">
            <span>Coherence [0 – 0.85]</span>
            <span
              className="h-2.5 w-24 rounded-full border border-white/[0.12]"
              style={{ background: "linear-gradient(90deg, #440154, #21918c, #fde725)" }}
            />
          </div>
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-[#f5c527]" />
            <span>Stable Comparison Location</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-[#e25b4b]" />
            <span>Published Study / GPS Station</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-[#6ed491]" />
            <span>High-Confidence Alignment Point (≥ 0.35)</span>
          </div>
        </div>
      </section>

      {/* 4. Literature Benchmarks & Disclosure */}
      <section className="px-6 py-5">
        <h3 className="text-xs font-semibold text-white">Reference Locations From Prior Studies</h3>
        <p className="mt-1 text-[11px] text-[#9a9c93]">
          {city.publishedLiterature.citation} — {city.publishedLiterature.reportedRate}
        </p>

        <div className="mt-3 divide-y divide-white/[0.06] border-t border-white/[0.06]">
          {city.publishedLiterature.zones.map((z) => (
            <div key={z.name} className="py-2.5">
              <div className="flex items-baseline justify-between gap-2">
                <span className="font-medium text-white">{z.name}</span>
                <span className="font-mono text-[10px] text-[#8e9088] tabular-nums">
                  {z.lat.toFixed(4)}°N, {z.lon.toFixed(4)}°E
                </span>
              </div>
              <div className="mt-0.5 font-mono text-[10px] text-[#f5c527]">
                {z.expectedSign}
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-[#9a9c93]">{z.note}</p>
            </div>
          ))}
        </div>

        <SubtleNote tone="warning" className="mt-4">
          <strong>Important Caveat:</strong> The interactive map background shows a 12-day radar
          coherence preview to demonstrate spatial clarity—it is <strong>not</strong> a multi-year
          subsidence trend by itself. All long-term rates represent single-track motion along the
          radar beam (<span className="font-mono">mm/yr</span>), not independent GPS validation.
        </SubtleNote>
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
      disabled={disabled}
      onClick={onToggle}
      className={cn(
        "flex w-full items-center justify-between gap-2 rounded-full px-3 py-1.5 text-left transition-colors",
        disabled
          ? "cursor-not-allowed opacity-35"
          : checked
          ? "bg-white/[0.07] text-white"
          : "text-[#8e9088] hover:bg-white/[0.03] hover:text-white"
      )}
    >
      <span className="flex min-w-0 items-center gap-2">
        {checked && !disabled ? (
          <Eye className="h-3.5 w-3.5 shrink-0 text-[#f5c527]" />
        ) : (
          <EyeOff className="h-3.5 w-3.5 shrink-0 text-[#5e6058]" />
        )}
        <span className="truncate text-xs">{label}</span>
      </span>
      {note && <span className="shrink-0 font-mono text-[10px] text-[#f5c527]">{note}</span>}
    </button>
  );
}
