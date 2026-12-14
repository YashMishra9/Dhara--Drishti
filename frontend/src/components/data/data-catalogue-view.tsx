"use client";

import { useMemo, useState } from "react";
import { ArrowUpDown, Search } from "lucide-react";
import type {
  CatalogEpochItem,
  CityInventorySummary,
  GapRecord,
  LicsarFrameRecord,
  Ph04BaselineState,
} from "@/lib/data/types";
import { cn, formatBytes } from "@/lib/utils";
import { CopyChip } from "@/components/ui/copy-chip";
import { Eyebrow } from "@/components/ui/badge";
import { useReadingMode } from "@/lib/mode-context";
import { ModeIndicatorNote } from "@/components/ui/mode-gate";
import { CaveatBlock } from "@/components/ui/caveat-block";

type TabId = "epochs" | "inventories" | "gaps" | "aux";

export function DataCatalogueView({
  epochs,
  cityInventories,
  gaps,
  licsarFrames,
  ph04,
}: {
  epochs: CatalogEpochItem[];
  cityInventories: CityInventorySummary[];
  gaps: GapRecord[];
  licsarFrames: LicsarFrameRecord[];
  ph04: Ph04BaselineState;
}) {
  const { isAdvanced } = useReadingMode();
  const [tab, setTab] = useState<TabId>("epochs");
  const [search, setSearch] = useState("");
  const [cityFilter, setCityFilter] = useState<string>("all");
  const [sortAsc, setSortAsc] = useState(true);

  const filteredEpochs = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = epochs.filter(
      (e) =>
        !q ||
        e.date.includes(q) ||
        e.parent_scene.toLowerCase().includes(q) ||
        e.burst_1.toLowerCase().includes(q) ||
        e.orbit_filename.toLowerCase().includes(q) ||
        e.orbit_sha256.toLowerCase().includes(q)
    );
    return sortAsc ? list : [...list].reverse();
  }, [epochs, search, sortAsc]);

  const filteredInventories = useMemo(() => {
    const q = search.trim().toLowerCase();
    return cityInventories.filter((r) => {
      if (cityFilter !== "all" && r.city !== cityFilter) return false;
      if (!q) return true;
      return (
        r.city.toLowerCase().includes(q) ||
        r.provider.toLowerCase().includes(q) ||
        String(r.track).includes(q)
      );
    });
  }, [cityInventories, cityFilter, search]);

  const filteredGaps = useMemo(() => {
    const q = search.trim().toLowerCase();
    return gaps.filter((g) => {
      if (cityFilter !== "all" && g.city !== cityFilter) return false;
      if (!q) return true;
      return (
        g.city.toLowerCase().includes(q) ||
        g.earlier.includes(q) ||
        g.later.includes(q) ||
        String(g.track).includes(q)
      );
    });
  }, [gaps, cityFilter, search]);

  return (
    <div className="space-y-10">
      <section className="max-w-3xl space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Eyebrow>WHERE THE DATA CAME FROM · VERIFIED CHECKSUMS</Eyebrow>
          <ModeIndicatorNote />
        </div>
        <h1 className="font-display text-2xl font-extrabold uppercase tracking-tight text-white sm:text-4xl">
          SATELLITE DATA CATALOGUE
        </h1>
        <p className="text-sm leading-relaxed text-[#9a9c93]">
          All radar imagery comes from public European{" "}
          <strong className="font-medium text-white">Sentinel-1</strong> archives (Alaska Satellite
          Facility and Copernicus). Administrative boundaries use{" "}
          <strong className="font-medium text-white">geoBoundaries (ODbL-1.0)</strong> and{" "}
          <strong className="font-medium text-white">DataMeet (CC-BY-SA-2.5-IN)</strong>.
        </p>
      </section>

      {/* Matte Summary Band */}
      <section className="grid grid-cols-2 gap-6 rounded-[24px] border border-white/[0.08] bg-[#191a17] px-6 py-6 sm:grid-cols-4 sm:gap-4 sm:divide-x sm:divide-white/[0.07]">
        <div className="sm:pr-5">
          <div className="text-xs text-[#8e9088]">Downloaded Radar Files</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-white tabular-nums">
            18.73 GB
          </div>
          <div className="mt-0.5 text-[11px] text-[#9a9c93]">
            61 observation dates · 1,046 file checksums verified
          </div>
        </div>
        <div className="sm:px-5">
          <div className="text-xs text-[#8e9088]">Flight Paths &amp; Elevation</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-white tabular-nums">
            305.3 MB
          </div>
          <div className="mt-0.5 text-[11px] text-[#9a9c93]">61 orbit files · GLO-30 terrain grid</div>
        </div>
        <div className="sm:px-5">
          <div className="text-xs text-[#8e9088]">Aligned Radar Stack</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-white tabular-nums">
            41.78 GB
          </div>
          <div className="mt-0.5 text-[11px] text-[#9a9c93]">25,389 × 2,847 complex radar grids</div>
        </div>
        <div className="sm:pl-5">
          <div className="text-xs text-[#8e9088]">Public Archive Audit</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-white tabular-nums">
            2,348 <span className="text-xs font-normal text-[#8e9088]">ASF</span> · 2,350{" "}
            <span className="text-xs font-normal text-[#8e9088]">CDSE</span>
          </div>
          <div className="mt-0.5 text-[11px] text-[#f5c527]">Checked across all 3 study cities</div>
        </div>
      </section>

      {/* Tabs, Search & Table */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap gap-1.5 rounded-full border border-white/[0.08] bg-[#191a17] p-1">
            {(
              [
                { id: "epochs", label: `Delhi Observation Dates (${epochs.length})` },
                { id: "inventories", label: `3-City Archive Counts (${cityInventories.length})` },
                { id: "gaps", label: `Gaps Between Passes (${gaps.length})` },
                { id: "aux", label: `File Types & Reference Maps (${licsarFrames.length})` },
              ] as const
            ).map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={cn(
                  "rounded-full px-3.5 py-1.5 text-xs transition-colors",
                  tab === t.id
                    ? "bg-[#f5c527] font-semibold text-[#121311]"
                    : "text-[#9a9c93] hover:text-white"
                )}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(tab === "inventories" || tab === "gaps") && (
              <select
                id="city-filter"
                name="cityFilter"
                aria-label="Filter by city"
                value={cityFilter}
                onChange={(e) => setCityFilter(e.target.value)}
                className="rounded-full border border-white/[0.1] bg-[#191a17] px-3.5 py-2 text-xs text-white focus:border-[#f5c527] focus:outline-none"
              >
                <option value="all">All Cities</option>
                <option value="delhi_ncr">Delhi NCR</option>
                <option value="kolkata">Kolkata</option>
                <option value="ahmedabad">Ahmedabad</option>
              </select>
            )}

            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#7e8078]" />
              <input
                id="catalogue-filter"
                name="catalogueFilter"
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search date, orbit, file hash..."
                className="w-56 rounded-full border border-white/[0.1] bg-[#191a17] py-2 pl-9 pr-4 font-mono text-xs text-white placeholder:text-[#6e7068] focus:border-[#f5c527] focus:outline-none"
              />
            </div>

            {tab === "epochs" && (
              <button
                type="button"
                onClick={() => setSortAsc((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.1] bg-[#191a17] px-3.5 py-2 text-xs text-[#e5e6df] hover:border-[#f5c527]/50"
              >
                <ArrowUpDown className="h-3.5 w-3.5 text-[#f5c527]" />
                {sortAsc ? "Oldest First" : "Newest First"}
              </button>
            )}
          </div>
        </div>

        {/* Tab 1 */}
        {tab === "epochs" && (
          <div className="max-h-[560px] overflow-auto border-y border-white/[0.08]">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 z-10 border-b border-white/[0.08] bg-[#121311] text-[11px] font-medium text-[#8e9088]">
                <tr>
                  <th className="py-3 pr-4">Observation Date</th>
                  {isAdvanced && <th className="py-3 pr-4">Orbit #</th>}
                  <th className="py-3 pr-4">
                    {isAdvanced ? "Radar Strips (IW2 Bursts)" : "Satellite Pass Window"}
                  </th>
                  <th className="py-3 pr-4">Status</th>
                  <th className="py-3 pr-4 text-right">Download Size</th>
                  {isAdvanced && <th className="py-3">Orbit File Checksum (SHA-256)</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {filteredEpochs.length === 0 ? (
                  <tr>
                    <td colSpan={isAdvanced ? 6 : 4} className="py-6 text-center text-xs text-[#8e9088]">
                      No observation dates match &ldquo;{search}&rdquo;.
                    </td>
                  </tr>
                ) : (
                  filteredEpochs.map((ep) => (
                    <tr key={ep.date} className="hover:bg-white/[0.025]">
                      <td className="whitespace-nowrap py-3 pr-4 font-mono font-medium text-white tabular-nums">
                        {ep.date}
                      </td>
                      {isAdvanced && (
                        <td className="py-3 pr-4 font-mono text-[#e5e6df] tabular-nums">
                          {ep.absolute_orbit}
                        </td>
                      )}
                      <td className="py-3 pr-4 font-mono text-[11px]">
                        {isAdvanced ? (
                          <>
                            <div className="text-[#e5e6df]">{ep.burst_1}</div>
                            <div className="text-[#7e8078]">{ep.burst_2}</div>
                          </>
                        ) : (
                          <div className="text-[#d6d8cf]">
                            Sentinel-1 Track 27 · 2 verified strips ({ep.date})
                          </div>
                        )}
                      </td>
                      <td className="py-3 pr-4 text-[11px] text-[#6ed491]">
                        {isAdvanced ? "Downloaded · Aligned · Paired" : "Verified & Included"}
                      </td>
                      <td className="whitespace-nowrap py-3 pr-4 text-right font-mono tabular-nums text-[#e5e6df]">
                        {formatBytes(ep.asf_catalog_bytes)}
                      </td>
                      {isAdvanced && (
                        <td className="py-3">
                          <CopyChip
                            value={ep.orbit_sha256}
                            display={`${ep.orbit_sha256.slice(0, 12)}...`}
                          />
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Tab 2 */}
        {tab === "inventories" && (
          <div className="overflow-x-auto border-y border-white/[0.08]">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
                <tr>
                  <th className="py-3 pr-4">City</th>
                  <th className="py-3 pr-4">Data Archive</th>
                  <th className="py-3 pr-4">Satellite Direction</th>
                  <th className="py-3 pr-4 text-right">Track #</th>
                  <th className="py-3 pr-4 text-right">Unique Dates</th>
                  <th className="py-3 pr-4 text-right">Radar Strip Records</th>
                  <th className="py-3">Date Range (UTC)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {filteredInventories.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-6 text-center text-xs text-[#8e9088]">
                      No city coverage records match your filter.
                    </td>
                  </tr>
                ) : (
                  filteredInventories.map((row) => (
                    <tr
                      key={`${row.city}-${row.provider}-${row.direction}-${row.track}`}
                      className="hover:bg-white/[0.025]"
                    >
                      <td className="py-3 pr-4 font-medium text-white">{row.city}</td>
                      <td className="py-3 pr-4 font-mono text-[#e5e6df]">{row.provider}</td>
                      <td className="py-3 pr-4 text-[#b7b9b2]">{row.direction}</td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-[#e5e6df]">
                        {row.track}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-white">
                        {row.unique_dates}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-[#8e9088]">
                        {row.burst_records}
                      </td>
                      <td className="py-3 font-mono text-[11px] text-[#9a9c93]">
                        {row.first_date} to {row.last_date}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Tab 3 */}
        {tab === "gaps" && (
          <div className="max-h-[500px] overflow-auto border-y border-white/[0.08]">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 z-10 border-b border-white/[0.08] bg-[#121311] text-[11px] font-medium text-[#8e9088]">
                <tr>
                  <th className="py-3 pr-4">City</th>
                  <th className="py-3 pr-4">Archive</th>
                  <th className="py-3 pr-4">Track</th>
                  <th className="py-3 pr-4">Previous Date</th>
                  <th className="py-3 pr-4">Next Date</th>
                  <th className="py-3 text-right">Days Apart</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {filteredGaps.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-xs text-[#8e9088]">
                      No pass-gap records match your filter.
                    </td>
                  </tr>
                ) : (
                  filteredGaps.slice(0, 120).map((g, idx) => (
                    <tr
                      key={`${g.city}-${g.track}-${g.earlier}-${idx}`}
                      className="hover:bg-white/[0.025]"
                    >
                      <td className="py-3 pr-4 text-white">{g.city}</td>
                      <td className="py-3 pr-4 font-mono text-[#e5e6df]">{g.provider}</td>
                      <td className="py-3 pr-4 font-mono text-[#e5e6df]">
                        {g.track} {g.direction}
                      </td>
                      <td className="py-3 pr-4 font-mono text-[#e5e6df]">{g.earlier}</td>
                      <td className="py-3 pr-4 font-mono text-[#e5e6df]">{g.later}</td>
                      <td className="py-3 text-right font-mono tabular-nums text-[#f5c527]">
                        {g.days} d
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Tab 4 */}
        {tab === "aux" && (
          <div className="space-y-8 pt-2">
            <div className="grid grid-cols-1 gap-8 rounded-[24px] border border-white/[0.08] bg-[#191a17] p-6 md:grid-cols-2">
              <div>
                <h3 className="text-xs font-semibold text-white">
                  Supporting Reference Files (Delhi NCR Pilot)
                </h3>
                <dl className="mt-3 divide-y divide-white/[0.06] text-xs">
                  <AuxRow label="Elevation Model (DEM)" value="Copernicus GLO-30 (3996×2232 px · 35.68 MB)" />
                  <AuxRow label="Sensor Calibration" value="S1A_AUX_CAL (626 KB official radar tone file)" />
                  <AuxRow label="Satellite Flight Paths" value="61 Precise Orbit .EOF files (269.00 MB · verified)" />
                  <AuxRow label="Map Grid & Units" value={`EPSG:${ph04.crsEpsg} (UTM Zone 43N) · ${ph04.units}`} />
                </dl>
              </div>
              <div>
                <h3 className="text-xs font-semibold text-white">
                  Scientific File Types Explained
                </h3>
                <dl className="mt-3 divide-y divide-white/[0.06] text-xs">
                  <AuxRow label="Aligned Radar Images" value="ENVI binary grids (25,389×2,847 · 552 MiB/date)" />
                  <AuxRow label="Interferograms" value="GeoTIFF complex maps (949×2,821 @ 9×3 averaging)" />
                  <AuxRow label="Unwrapped Phase Maps" value="Float rasters + XML headers (10.71 MB/pair)" />
                  <AuxRow label="Final Movement Maps" value="GeoTIFF + HDF5 velocity grids (from MintPy)" />
                </dl>
              </div>
            </div>

            <div className="overflow-x-auto border-y border-white/[0.08]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
                  <tr>
                    <th className="py-3 pr-4">City</th>
                    <th className="py-3 pr-4">COMET-LiCSAR Reference Frame</th>
                    <th className="py-3 pr-4">City Area Covered</th>
                    <th className="py-3 pr-4 text-right">Available Products</th>
                    <th className="py-3 pr-4 text-right">Time Span</th>
                    <th className="py-3">How It Helps</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.05]">
                  {licsarFrames.map((f) => (
                    <tr key={f.frame} className="hover:bg-white/[0.025]">
                      <td className="py-3 pr-4 font-medium text-white">{f.city}</td>
                      <td className="py-3 pr-4 font-mono text-[#f5c527]">{f.frame}</td>
                      <td className="py-3 pr-4 text-[#e5e6df]">
                        {f.full_aoi ? "Complete" : "Partial"}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-white">
                        {f.portal_products}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-[#b7b9b2]">
                        {f.portal_max_network_years} yr
                      </td>
                      <td className="py-3 text-[#8e9088]">External comparison archive (B2)</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      <CaveatBlock />
    </div>
  );
}

function AuxRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-2.5">
      <dt className="text-[#8e9088]">{label}</dt>
      <dd className="text-right font-mono text-[11px] text-[#e5e6df]">{value}</dd>
    </div>
  );
}
