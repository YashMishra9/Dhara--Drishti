"use client";

import { useMemo, useState } from "react";
import { ArrowUpDown, Download, ExternalLink, FileCode2, FileSpreadsheet, FileText, Globe, Search } from "lucide-react";
import type {
  CatalogEpochItem,
  CityInventorySummary,
  DelhiB0RasterMeta,
  GapRecord,
  LicsarFrameRecord,
  Ph04BaselineState,
} from "@/lib/data/types";
import { cn, formatBytes } from "@/lib/utils";
import { CopyChip } from "@/components/ui/copy-chip";
import { Eyebrow } from "@/components/ui/badge";
import { useReadingMode } from "@/lib/mode-context";
import { CaveatBlock } from "@/components/ui/caveat-block";
import { usePublishPageContext } from "@/lib/chat/chat-context";

interface DeliverablesManifestShape {
  generated_utc: string;
  pdf_brief: {
    title: string;
    filename: string;
    path: string;
    bytes: number;
    sha256: string;
    pages: number;
    description: string;
  };
  csv_exports: Array<{
    id: string;
    title: string;
    filename: string;
    path: string;
    bytes: number;
    sha256: string;
    rows: number;
    description: string;
  }>;
  configs: Array<{
    id: string;
    title: string;
    path: string;
    bytes: number;
    sha256: string;
    description: string;
  }>;
  static_api_endpoints: Array<{ title: string; path: string }>;
}

type TabId = "downloads" | "epochs" | "inventories" | "gaps" | "aux";

export function DataCatalogueView({
  epochs,
  cityInventories,
  gaps,
  licsarFrames,
  ph04,
  delhiB0Raster,
  deliverables,
}: {
  epochs: CatalogEpochItem[];
  cityInventories: CityInventorySummary[];
  gaps: GapRecord[];
  licsarFrames: LicsarFrameRecord[];
  ph04: Ph04BaselineState;
  delhiB0Raster: DelhiB0RasterMeta;
  deliverables: DeliverablesManifestShape;
}) {
  const { isAdvanced } = useReadingMode();
  const [tab, setTab] = useState<TabId>("downloads");
  const [search, setSearch] = useState("");
  const [cityFilter, setCityFilter] = useState<string>("all");
  const [sortAsc, setSortAsc] = useState(true);

  usePublishPageContext("/data", {
    pageTitle: "Data Catalogue",
    summary: `Browsing deliverables, GeoTIFFs, 61-epoch scene inventory, and static API endpoints (tab: ${tab}${cityFilter !== "all" ? `, city: ${cityFilter}` : ""}).`,
    catalogueTab: tab,
    catalogueSearch: search.trim() || undefined,
  });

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
      <section className="max-w-3xl space-y-2">
        <Eyebrow>WHERE THE DATA CAME FROM · VERIFIED CHECKSUMS</Eyebrow>
        <h1 className="font-display text-2xl font-extrabold uppercase tracking-tight text-white sm:text-3xl">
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
      <section className="grid grid-cols-2 gap-6 rounded-2xl border border-white/[0.08] bg-[#181916] px-6 py-5 sm:grid-cols-4 sm:gap-4 sm:divide-x sm:divide-white/[0.07]">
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
                { id: "downloads", label: "Public Downloads & PDF Brief" },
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

        {/* Tab 0: Public Downloads, Regional Brief PDF, GeoTIFFs, CSVs, Configs & Static API */}
        {tab === "downloads" && (
          <div className="space-y-8 pt-2">
            {/* Regional Brief Hero Card */}
            <div className="flex flex-col justify-between gap-5 rounded-[24px] border border-[#f5c527]/30 bg-[#1c1d18] p-6 md:flex-row md:items-center">
              <div className="space-y-1.5">
                <div className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-[#f5c527]">
                  <FileText className="h-3.5 w-3.5" />
                  Official Regional Briefing · {deliverables.pdf_brief.pages} Pages (A4 PDF)
                </div>
                <h2 className="text-base font-bold text-white sm:text-lg">
                  {deliverables.pdf_brief.title}
                </h2>
                <p className="max-w-2xl text-xs leading-relaxed text-[#b7b9b2]">
                  {deliverables.pdf_brief.description}
                </p>
                {isAdvanced && (
                  <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px]">
                    <span className="font-mono text-[#8e9088]">
                      Size: {formatBytes(deliverables.pdf_brief.bytes)}
                    </span>
                    <CopyChip
                      value={deliverables.pdf_brief.sha256}
                      display={`SHA-256: ${deliverables.pdf_brief.sha256.slice(0, 12)}...`}
                    />
                  </div>
                )}
              </div>
              <div className="flex shrink-0 flex-wrap gap-2.5">
                <a
                  href={deliverables.pdf_brief.path}
                  download
                  className="inline-flex items-center gap-2 rounded-full bg-[#f5c527] px-5 py-2.5 text-xs font-bold text-[#121311] transition-colors hover:bg-[#ffd647]"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Download PDF Brief</span>
                </a>
                <a
                  href={deliverables.pdf_brief.path}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.14] bg-[#141512] px-4 py-2.5 text-xs text-white transition-colors hover:border-[#f5c527]"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  <span>Open in Tab</span>
                </a>
              </div>
            </div>

            {/* Verified CSV Exports & Derived Boundaries */}
            <div className="space-y-3">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                  <FileSpreadsheet className="h-4 w-4 text-[#f5c527]" />
                  Ready-to-Use CSV Tables &amp; Vector Polygons
                </h3>
                <span className="text-[11px] text-[#8e9088]">
                  Includes CRS, units, noise floor &amp; Validation Grade B headers
                </span>
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {deliverables.csv_exports.map((c) => (
                  <div
                    key={c.id}
                    className="flex flex-col justify-between gap-4 rounded-[20px] border border-white/[0.08] bg-[#191a17] p-5"
                  >
                    <div className="space-y-1.5">
                      <div className="font-mono text-[10px] text-[#f5c527]">
                        {c.rows.toLocaleString("en-US")} rows · {formatBytes(c.bytes)}
                      </div>
                      <div className="text-xs font-semibold text-white">{c.title}</div>
                      <p className="text-[11px] leading-relaxed text-[#9a9c93]">{c.description}</p>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.06] pt-3">
                      <a
                        href={c.path}
                        download
                        className="inline-flex items-center gap-1.5 rounded-full bg-white/[0.08] px-3 py-1.5 text-[11px] font-medium text-white transition-colors hover:bg-[#f5c527] hover:text-[#121311]"
                      >
                        <Download className="h-3 w-3" />
                        <span>Download CSV</span>
                      </a>
                      {isAdvanced && (
                        <CopyChip value={c.sha256} display={`${c.sha256.slice(0, 10)}...`} />
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Original 4 MOD-09 GeoTIFF Release Assets */}
            <div className="space-y-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                  <Globe className="h-4 w-4 text-[#6ed491]" />
                  Original Scientific GeoTIFF Rasters (GitHub Release{" "}
                  <span className="font-mono text-[#6ed491]">ph04-b0-delhi-v1</span>)
                </h3>
                <a
                  href="https://github.com/YashMishra9/Dhara--Drishti/releases/tag/ph04-b0-delhi-v1"
                  target="_blank"
                  rel="noreferrer"
                  className="text-[11px] text-[#f5c527] underline underline-offset-2 hover:text-white"
                >
                  Open Release &amp; SHA256SUMS.txt ↗
                </a>
              </div>
              <div className="overflow-x-auto rounded-[20px] border border-white/[0.08] bg-[#191a17]">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
                    <tr>
                      <th className="px-4 py-3">GeoTIFF Layer</th>
                      <th className="px-4 py-3">CRS / NoData</th>
                      <th className="px-4 py-3">Units</th>
                      <th className="px-4 py-3 text-right">File Size</th>
                      {isAdvanced && <th className="px-4 py-3">SHA-256 Checksum</th>}
                      <th className="px-4 py-3 text-right">Download</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.05]">
                    {delhiB0Raster.release_assets.map((asset) => (
                      <tr key={asset.id} className="hover:bg-white/[0.025]">
                        <td className="px-4 py-3">
                          <div className="font-medium text-white">{asset.label}</div>
                          <div className="font-mono text-[10px] text-[#8e9088]">{asset.filename}</div>
                        </td>
                        <td className="px-4 py-3 font-mono text-[11px] text-[#d6d8cf]">
                          {asset.crs} · NoData {asset.nodata}
                        </td>
                        <td className="px-4 py-3 text-[11px] text-[#b7b9b2]">{asset.units}</td>
                        <td className="px-4 py-3 text-right font-mono tabular-nums text-[#e5e6df]">
                          {formatBytes(asset.size_bytes)}
                        </td>
                        {isAdvanced && (
                          <td className="px-4 py-3">
                            <CopyChip
                              value={asset.sha256}
                              display={`${asset.sha256.slice(0, 12)}...`}
                            />
                          </td>
                        )}
                        <td className="px-4 py-3 text-right">
                          <a
                            href={asset.url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-full border border-white/[0.14] bg-[#141512] px-3 py-1 text-[11px] text-white hover:border-[#f5c527] hover:text-[#f5c527]"
                          >
                            <Download className="h-3 w-3" />
                            <span>.tif</span>
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-[11px] text-[#8e9088]">
                GeoTIFF License: Derived from ESA Copernicus Sentinel-1 IW SLC (2021–2022) via ASF
                DAAC; open CC-BY-4.0 / MIT processing code. Boundaries: geoBoundaries IND ADM2
                (ODbL-1.0) &amp; DataMeet Delhi Wards (CC-BY-SA-2.5-IN).
              </p>
            </div>

            {/* Reproducible Configs & Static Read-Only STAC JSON API (Advanced Mode) */}
            {isAdvanced && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="rounded-[20px] border border-white/[0.08] bg-[#191a17] p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-white">
                      <FileCode2 className="h-4 w-4 text-[#f5c527]" />
                      Reproducible Pipeline Configs (YAML)
                    </h3>
                    <a
                      href="/downloads/SHA256SUMS_deliverables.txt"
                      download
                      className="font-mono text-[10px] text-[#f5c527] underline"
                    >
                      SHA256SUMS_deliverables.txt
                    </a>
                  </div>
                  <div className="divide-y divide-white/[0.06] text-xs">
                    {deliverables.configs.map((cfg) => (
                      <div key={cfg.id} className="flex items-center justify-between gap-3 py-2.5">
                        <div>
                          <div className="font-mono font-medium text-white">{cfg.title}</div>
                          <div className="text-[11px] text-[#8e9088]">{cfg.description}</div>
                        </div>
                        <a
                          href={cfg.path}
                          download
                          className="shrink-0 rounded-full border border-white/[0.12] bg-[#141512] px-3 py-1 font-mono text-[10px] text-[#e5e6df] hover:border-[#f5c527]"
                        >
                          Download
                        </a>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-[20px] border border-white/[0.08] bg-[#191a17] p-5 space-y-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
                    Static STAC / JSON Programmatic Endpoints (v1)
                  </h3>
                  <p className="text-[11px] leading-relaxed text-[#9a9c93]">
                    Read-only edge-cached JSON endpoints exposing extent, checksums, and gate
                    records without requiring an active processing database.
                  </p>
                  <div className="divide-y divide-white/[0.06] text-xs">
                    {deliverables.static_api_endpoints.map((ep) => (
                      <div key={ep.path} className="flex items-center justify-between gap-3 py-2.5">
                        <div>
                          <div className="font-medium text-white">{ep.title}</div>
                          <div className="font-mono text-[11px] text-[#6ed491]">{ep.path}</div>
                        </div>
                        <a
                          href={ep.path}
                          target="_blank"
                          rel="noreferrer"
                          className="shrink-0 rounded-full border border-white/[0.12] bg-[#141512] px-3 py-1 font-mono text-[10px] text-white hover:border-[#f5c527]"
                        >
                          Inspect JSON
                        </a>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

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
