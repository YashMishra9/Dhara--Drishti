"use client";
import { additions } from "@/lib/data/releases";

import { contextNotes, contextSources } from "@/lib/scientific-context";
import { useMemo, useState } from "react";
import { Button, ScrollTable, Empty } from "@/components/ui/controls";
import {
  ArrowUpDown,
  Download,
  ExternalLink,
  FileCode2,
  FileSpreadsheet,
  FileText,
  Globe,
  Search,
} from "lucide-react";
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
  const [verification, verify] = useState<Record<string, string>>({});
  const [sortAsc, setSortAsc] = useState(true);

  usePublishPageContext("/data", {
    pageTitle: "Data Catalogue",
    summary: `Browsing deliverables, GeoTIFFs, 61-epoch scene inventory, and static API endpoints (tab: ${tab}${cityFilter !== "all" ? `, city: ${cityFilter}` : ""}).`,
    catalogueTab: tab,
    catalogueSearch: search.trim() || undefined,
  });

  const additionalDates = Object.values(additions).flatMap(
    ({ meta, dataset, dates }) =>
      (dates ?? []).map((date) => ({
        city: meta.city_id,
        run: meta.run_id,
        date,
        dataset,
      })),
  );
  const visibleDates = additionalDates
    .filter((d) =>
      Object.values(d)
        .join(" ")
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
    )
    .sort((a, b) => (sortAsc ? 1 : -1) * a.date.localeCompare(b.date));
  const filteredEpochs = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = epochs.filter(
      (e) =>
        !q ||
        e.date.includes(q) ||
        e.parent_scene.toLowerCase().includes(q) ||
        e.burst_1.toLowerCase().includes(q) ||
        e.burst_2.toLowerCase().includes(q) ||
        String(e.absolute_orbit).includes(q) ||
        e.orbit_filename.toLowerCase().includes(q) ||
        e.orbit_sha256.toLowerCase().includes(q),
    );
    return list.sort(
      (a, b) => (sortAsc ? 1 : -1) * a.date.localeCompare(b.date),
    );
  }, [epochs, search, sortAsc]);

  const filteredInventories = useMemo(() => {
    const q = search.trim().toLowerCase();
    return cityInventories
      .filter((r) => {
        if (cityFilter !== "all" && r.city !== cityFilter) return false;
        if (!q) return true;
        return (
          r.city.toLowerCase().includes(q) ||
          r.provider.toLowerCase().includes(q) ||
          String(r.track).includes(q)
        );
      })
      .sort(
        (a, b) =>
          (sortAsc ? 1 : -1) *
          (a.city.localeCompare(b.city) || a.track - b.track),
      );
  }, [cityInventories, cityFilter, search, sortAsc]);

  const filteredGaps = useMemo(() => {
    const q = search.trim().toLowerCase();
    return gaps
      .filter((g) => {
        if (cityFilter !== "all" && g.city !== cityFilter) return false;
        if (!q) return true;
        return (
          g.city.toLowerCase().includes(q) ||
          g.earlier.includes(q) ||
          g.later.includes(q) ||
          String(g.track).includes(q)
        );
      })
      .sort((a, b) => (sortAsc ? 1 : -1) * a.earlier.localeCompare(b.earlier));
  }, [gaps, cityFilter, search, sortAsc]);
  const query = search.trim().toLowerCase();
  const frames = licsarFrames
    .filter((f) =>
      [f.city, f.frame, f.product_directory]
        .join(" ")
        .toLowerCase()
        .includes(query),
    )
    .sort((a, b) => (sortAsc ? 1 : -1) * a.frame.localeCompare(b.frame));
  const files = [
    ...[
      deliverables.pdf_brief,
      ...deliverables.csv_exports,
      ...deliverables.configs,
    ].map((d) => ({
      title: d.title,
      path: d.path,
      size: d.bytes,
      hash: d.sha256,
    })),
    ...Object.values(additions).flatMap(({ meta, dataset, supplements }) =>
      [...meta.release_assets, ...(supplements ?? [])].map((d) => ({
        title: [
          meta.city_id,
          dataset,
          meta.run_id,
          meta.epoch_start,
          meta.epoch_end,
          d.label ?? d.filename,
        ].join(" · "),
        path: d.url,
        size: d.size_bytes,
        hash: d.sha256,
      })),
    ),
    ...delhiB0Raster.release_assets.map((d) => ({
      title: d.label,
      path: d.url,
      size: d.size_bytes,
      hash: d.sha256,
    })),
    ...deliverables.static_api_endpoints.map((d) => ({
      title: d.title,
      path: d.path,
      size: null,
      hash: null,
    })),
  ]
    .filter((d) =>
      [d.title, d.path, d.hash].join(" ").toLowerCase().includes(query),
    )
    .sort((a, b) => (sortAsc ? 1 : -1) * a.title.localeCompare(b.title));
  async function check(path: string, expected: string) {
    const update = (value: string) =>
      verify((prev) => ({ ...prev, [path]: value }));
    update("Checking…");
    try {
      const res = await fetch(path, { cache: "no-store" });
      if (!res.ok) throw new Error();
      const buffer = await crypto.subtle.digest(
        "SHA-256",
        await res.arrayBuffer(),
      );
      const actual = Array.from(new Uint8Array(buffer), (b) =>
        b.toString(16).padStart(2, "0"),
      ).join("");
      update(actual === expected ? "Verified" : "Mismatch");
    } catch {
      update("Check unavailable");
    }
  }
  const count = {
    epochs: filteredEpochs.length + visibleDates.length,
    downloads: files.length,
    aux: frames.length,
    inventories: filteredInventories.length,
    gaps: filteredGaps.length,
  }[tab];

  return (
    <div className="space-y-10">
      <section className="max-w-3xl space-y-2">
        <Eyebrow>Sources · Files and provenance</Eyebrow>
        <h1 className="font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
          Data catalogue
        </h1>
        <details className="text-sm text-muted">
          <summary className="cursor-pointer text-accent">
            X1 NISAR and X2 groundwater evidence
          </summary>
          {contextNotes.map((note, i) => (
            <p key={i} className="mt-2">
              {note}{" "}
              <a
                className="underline"
                download
                href={"/data/" + contextSources[i]}
              >
                Download X{i + 1} evidence (JSON)
              </a>
            </p>
          ))}
          <p>
            Archive SHA-256 values use the original file bytes. The rainfall
            JSON uses CRLF in the source archive. Its LF distribution SHA-256 is{" "}
            <code className="break-all">
              24a0550cfa41fc98f7b476616f5e74f0c8e8f5ded357cada5129e91887edfbc6
            </code>
            .
          </p>
        </details>
        <p className="text-sm leading-relaxed text-muted">
          Baseline radar imagery comes from public European{" "}
          <strong className="font-medium text-ink">Sentinel-1</strong> archives
          (Alaska Satellite Facility and Copernicus). Administrative boundaries
          use{" "}
          <strong className="font-medium text-ink">
            geoBoundaries (ODbL-1.0)
          </strong>{" "}
          and{" "}
          <strong className="font-medium text-ink">
            DataMeet (CC-BY-SA-2.5-IN)
          </strong>
          . Screening overlays cite{" "}
          <strong className="font-medium text-ink">
            OpenStreetMap (ODbL-1.0)
          </strong>
          ,{" "}
          <strong className="font-medium text-ink">
            Open-Meteo / ERA5 (CC-BY-4.0)
          </strong>
          , and <strong className="font-medium text-ink">CGWB / NWIC</strong>.
        </p>
      </section>

      {/* Matte Summary Band */}
      <section className="grid grid-cols-2 gap-6 rounded-xl border border-ink/[0.08] bg-panel px-6 py-5 sm:grid-cols-4 sm:gap-4 sm:divide-x sm:divide-ink/[0.07]">
        <div className="sm:pr-5">
          <div className="text-xs text-muted">Downloaded Radar Files</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-ink tabular-nums">
            18.73 GB
          </div>
          <div className="mt-0.5 text-[11px] text-muted">
            61 observation dates · 1,046 file checksums verified
          </div>
        </div>
        <div className="sm:px-5">
          <div className="text-xs text-muted">Flight Paths &amp; Elevation</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-ink tabular-nums">
            305.3 MB
          </div>
          <div className="mt-0.5 text-[11px] text-muted">
            61 orbit files · GLO-30 terrain grid
          </div>
        </div>
        <div className="sm:px-5">
          <div className="text-xs text-muted">Aligned Radar Stack</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-ink tabular-nums">
            41.78 GB
          </div>
          <div className="mt-0.5 text-[11px] text-muted">
            25,389 × 2,847 complex radar grids
          </div>
        </div>
        <div className="sm:pl-5">
          <div className="text-xs text-muted">Public Archive Audit</div>
          <div className="mt-1.5 font-mono text-2xl font-semibold text-ink tabular-nums">
            2,348 <span className="text-xs font-normal text-muted">ASF</span> ·
            2,350 <span className="text-xs font-normal text-muted">CDSE</span>
          </div>
          <div className="mt-0.5 text-[11px] text-accent">
            Checked across all 3 study cities
          </div>
        </div>
      </section>

      {/* Tabs, Search & Table */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap gap-1.5 rounded-lg border border-ink/[0.08] bg-panel p-1">
            {(
              [
                { id: "downloads", label: "Downloads" },
                {
                  id: "epochs",
                  label: `Observations (${epochs.length + additionalDates.length})`,
                },
                {
                  id: "inventories",
                  label: `Archives (${cityInventories.length})`,
                },
                { id: "gaps", label: `Gaps (${gaps.length})` },
                { id: "aux", label: `References (${licsarFrames.length})` },
              ] as const
            ).map((t) => (
              <button
                key={t.id}
                type="button"
                aria-pressed={tab === t.id}
                onClick={() => {
                  setTab(t.id);
                  setSearch("");
                  setCityFilter("all");
                  setSortAsc(true);
                }}
                className={cn(
                  "rounded-lg px-3.5 py-1.5 text-xs transition-colors",
                  tab === t.id
                    ? "bg-accent font-semibold text-canvas"
                    : "text-muted hover:text-ink",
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
                className="rounded-lg border border-ink/[0.1] bg-panel px-3.5 py-2 text-xs text-ink focus:border-accent focus:outline-none"
              >
                <option value="all">All Cities</option>
                <option value="delhi_ncr">Delhi NCR</option>
                <option value="kolkata">Kolkata</option>
                <option value="ahmedabad">Ahmedabad</option>
              </select>
            )}

            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-muted" />
              <input
                aria-label="Search catalogue"
                id="catalogue-filter"
                name="catalogueFilter"
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={
                  tab === "downloads"
                    ? "File, type or SHA-256"
                    : tab === "epochs"
                      ? "Date, orbit or SHA-256"
                      : tab === "aux"
                        ? "City or frame"
                        : "City or track"
                }
                className="w-56 rounded-lg border border-ink/[0.1] bg-panel py-2 pl-9 pr-4 font-mono text-xs text-ink placeholder:text-muted focus:border-accent focus:outline-none"
              />
            </div>

            {
              <button
                aria-label="Change catalogue order"
                type="button"
                onClick={() => setSortAsc((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink/[0.1] bg-panel px-3.5 py-2 text-xs text-ink hover:border-accent/50"
              >
                <ArrowUpDown className="h-3.5 w-3.5 text-accent" />
                {tab === "epochs" || tab === "gaps"
                  ? sortAsc
                    ? "Oldest first"
                    : "Newest first"
                  : sortAsc
                    ? "A–Z"
                    : "Z–A"}
              </button>
            }
          </div>
        </div>

        <p aria-live="polite" className="text-xs text-muted">
          {count}{" "}
          {tab === "aux" ? "matching reference frames" : "matching records"}
        </p>
        {tab === "downloads" && (
          <>
            <div className="surface p-4 text-xs text-soft">
              <strong>
                Pilot published {deliverables.generated_utc.slice(0, 10)} ·
                Delhi B0
              </strong>
              <p className="my-2">
                Compare the received file with its published SHA-256. CSV and
                YAML line endings may differ between builds. Investigate
                mismatches before reuse. External rasters have separate release
                checksums.
              </p>
              {files.length === 0 ? (
                <Empty>
                  No matching files.{" "}
                  <button className="text-accent" onClick={() => setSearch("")}>
                    Clear search
                  </button>
                </Empty>
              ) : (
                <ScrollTable label="Download inventory">
                  <thead>
                    <tr>
                      <th>File</th>
                      <th>Size</th>
                      <th>Published SHA-256</th>
                      <th>Integrity</th>
                    </tr>
                  </thead>
                  <tbody>
                    {files.map((d) => (
                      <tr key={d.path}>
                        <td>
                          <a
                            href={d.path}
                            className="text-accent hover:underline"
                          >
                            {d.title}
                          </a>
                          <div className="text-muted mt-1">
                            {d.path.split("/").pop()}
                          </div>
                        </td>
                        <td>{d.size === null ? "—" : formatBytes(d.size)}</td>
                        <td>
                          {d.hash ? (
                            <CopyChip
                              value={d.hash}
                              display={d.hash.slice(0, 12) + "…"}
                            />
                          ) : (
                            "Unavailable"
                          )}
                        </td>
                        <td>
                          {d.hash && d.path.startsWith("/downloads/") ? (
                            <div className="flex gap-2 items-center">
                              <Button
                                disabled={verification[d.path] === "Checking…"}
                                onClick={() => check(d.path, d.hash!)}
                              >
                                Check
                              </Button>
                              <span
                                role="status"
                                className={
                                  verification[d.path] === "Mismatch"
                                    ? "text-danger"
                                    : "text-ink"
                                }
                              >
                                {verification[d.path]}
                              </span>
                            </div>
                          ) : d.hash ? (
                            "GitHub release"
                          ) : (
                            "—"
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </ScrollTable>
              )}
            </div>
          </>
        )}
        {/* Tab 0: Public Downloads, Regional Brief PDF, GeoTIFFs, CSVs, Configs & Static API */}
        {tab === "downloads" && !query && (
          <div className="space-y-8 pt-2">
            {/* Regional Brief Hero Card */}
            <div className="flex flex-col justify-between gap-5 rounded-xl border border-accent/30 bg-panel p-6 md:flex-row md:items-center">
              <div className="space-y-1.5">
                <div className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-accent">
                  <FileText className="h-3.5 w-3.5" />
                  Official Regional Briefing · {
                    deliverables.pdf_brief.pages
                  }{" "}
                  Pages (A4 PDF)
                </div>
                <h2 className="text-base font-bold text-ink sm:text-lg">
                  {deliverables.pdf_brief.title}
                </h2>
                <p className="max-w-2xl text-xs leading-relaxed text-soft">
                  {deliverables.pdf_brief.description}
                </p>
                {isAdvanced && (
                  <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px]">
                    <span className="font-mono text-muted">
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
                  className="inline-flex items-center gap-2 rounded-lg bg-accent px-5 py-2.5 text-xs font-bold text-canvas transition-colors hover:bg-accent"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Download PDF Brief</span>
                </a>
                <a
                  href={deliverables.pdf_brief.path}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-ink/[0.14] bg-canvas px-4 py-2.5 text-xs text-ink transition-colors hover:border-accent"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  <span>Open in Tab</span>
                </a>
              </div>
            </div>

            {/* Verified CSV Exports & Derived Boundaries */}
            <div className="space-y-3">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
                  <FileSpreadsheet className="h-4 w-4 text-accent" />
                  Ready-to-Use CSV Tables &amp; Vector Polygons
                </h3>
                <span className="text-[11px] text-muted">
                  Includes CRS, units, noise floor &amp; Validation Grade B
                  headers
                </span>
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {deliverables.csv_exports.map((c) => (
                  <div
                    key={c.id}
                    className="flex flex-col justify-between gap-4 rounded-xl border border-ink/[0.08] bg-panel p-5"
                  >
                    <div className="space-y-1.5">
                      <div className="font-mono text-[11px] text-accent">
                        {c.rows.toLocaleString("en-US")} rows ·{" "}
                        {formatBytes(c.bytes)}
                      </div>
                      <div className="text-xs font-semibold text-ink">
                        {c.title}
                      </div>
                      <p className="text-[11px] leading-relaxed text-muted">
                        {c.description}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-ink/[0.06] pt-3">
                      <a
                        href={c.path}
                        download
                        className="inline-flex items-center gap-1.5 rounded-lg bg-ink/[0.08] px-3 py-1.5 text-[11px] font-medium text-ink transition-colors hover:bg-accent hover:text-canvas"
                      >
                        <Download className="h-3 w-3" />
                        <span>Download CSV</span>
                      </a>
                      {isAdvanced && (
                        <CopyChip
                          value={c.sha256}
                          display={`${c.sha256.slice(0, 10)}...`}
                        />
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Original 4 MOD-09 GeoTIFF Release Assets */}
            <div className="space-y-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
                  <Globe className="h-4 w-4 text-accent" />
                  Original Scientific GeoTIFF Rasters (GitHub Release{" "}
                  <span className="font-mono text-accent">
                    ph04-b0-delhi-v1
                  </span>
                  )
                </h3>
                <a
                  href="https://github.com/YashMishra9/Dhara--Drishti/releases/tag/ph04-b0-delhi-v1"
                  target="_blank"
                  rel="noreferrer"
                  className="text-[11px] text-accent underline underline-offset-2 hover:text-ink"
                >
                  Open Release &amp; SHA256SUMS.txt ↗
                </a>
              </div>
              <div className="relative overflow-x-auto rounded-xl border border-ink/[0.08] bg-panel">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
                    <tr>
                      <th className="px-4 py-3">GeoTIFF Layer</th>
                      <th className="px-4 py-3">CRS / NoData</th>
                      <th className="px-4 py-3">Units</th>
                      <th className="px-4 py-3 text-right">File Size</th>
                      {isAdvanced && (
                        <th className="px-4 py-3">SHA-256 Checksum</th>
                      )}
                      <th className="px-4 py-3 text-right">Download</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink/[0.05]">
                    {delhiB0Raster.release_assets.map((asset) => (
                      <tr key={asset.id} className="hover:bg-ink/[0.025]">
                        <td className="px-4 py-3">
                          <div className="font-medium text-ink">
                            {asset.label}
                          </div>
                          <div className="font-mono text-[11px] text-muted">
                            {asset.filename}
                          </div>
                        </td>
                        <td className="px-4 py-3 font-mono text-[11px] text-soft">
                          {asset.crs} · NoData {asset.nodata}
                        </td>
                        <td className="px-4 py-3 text-[11px] text-soft">
                          {asset.units}
                        </td>
                        <td className="px-4 py-3 text-right font-mono tabular-nums text-ink">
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
                            className="inline-flex items-center gap-1 rounded-lg border border-ink/[0.14] bg-canvas px-3 py-1 text-[11px] text-ink hover:border-accent hover:text-accent"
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
              <p className="text-[11px] text-muted">
                GeoTIFF License: Derived from ESA Copernicus Sentinel-1 IW SLC
                (2021–2022) via ASF DAAC; open CC-BY-4.0 / MIT processing code.
                Boundaries: geoBoundaries IND ADM2 (ODbL-1.0) &amp; DataMeet
                Delhi Wards (CC-BY-SA-2.5-IN).
              </p>
            </div>

            {/* Reproducible Configs & Static Read-Only STAC JSON API (Advanced Mode) */}
            {isAdvanced && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="rounded-xl border border-ink/[0.08] bg-panel p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-ink">
                      <FileCode2 className="h-4 w-4 text-accent" />
                      Reproducible Pipeline Configs (YAML)
                    </h3>
                    <a
                      href="/downloads/SHA256SUMS_deliverables.txt"
                      download
                      className="font-mono text-[11px] text-accent underline"
                    >
                      SHA256SUMS_deliverables.txt
                    </a>
                  </div>
                  <div className="divide-y divide-ink/[0.06] text-xs">
                    {deliverables.configs.map((cfg) => (
                      <div
                        key={cfg.id}
                        className="flex items-center justify-between gap-3 py-2.5"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="break-all font-mono font-medium text-ink">
                            {cfg.title}
                          </div>
                          <div className="text-[11px] text-muted">
                            {cfg.description}
                          </div>
                        </div>
                        <a
                          href={cfg.path}
                          download
                          className="shrink-0 rounded-lg border border-ink/[0.12] bg-canvas px-3 py-1 font-mono text-[11px] text-ink hover:border-accent"
                        >
                          Download
                        </a>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl border border-ink/[0.08] bg-panel p-5 space-y-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-ink">
                    Static STAC / JSON Programmatic Endpoints (v1)
                  </h3>
                  <p className="text-[11px] leading-relaxed text-muted">
                    Read-only edge-cached JSON endpoints exposing extent,
                    checksums, and gate records without requiring an active
                    processing database.
                  </p>
                  <div className="divide-y divide-ink/[0.06] text-xs">
                    {deliverables.static_api_endpoints.map((ep) => (
                      <div
                        key={ep.path}
                        className="flex items-center justify-between gap-3 py-2.5"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="font-medium text-ink">{ep.title}</div>
                          <div className="break-all font-mono text-[11px] text-accent">
                            {ep.path}
                          </div>
                        </div>
                        <a
                          href={ep.path}
                          target="_blank"
                          rel="noreferrer"
                          className="shrink-0 rounded-lg border border-ink/[0.12] bg-canvas px-3 py-1 font-mono text-[11px] text-ink hover:border-accent"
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
          <div className="max-h-[560px] overflow-auto border-y border-ink/[0.08]">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 z-10 border-b border-ink/[0.08] bg-canvas text-[11px] font-medium text-muted">
                <tr>
                  <th className="py-3 pr-4">Observation Date</th>
                  {isAdvanced && <th className="py-3 pr-4">Orbit #</th>}
                  <th className="py-3 pr-4">
                    {isAdvanced
                      ? "Radar Strips (IW2 Bursts)"
                      : "Satellite Pass Window"}
                  </th>
                  <th className="py-3 pr-4">Status</th>
                  <th className="py-3 pr-4 text-right">Download Size</th>
                  {isAdvanced && (
                    <th className="py-3">Orbit File Checksum (SHA-256)</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-ink/[0.05]">
                {visibleDates.map((row) => (
                  <tr key={row.dataset + row.date}>
                    <td>{row.date}</td>
                    <td colSpan={isAdvanced ? 5 : 3}>
                      {row.city} · {row.run} · {row.dataset} · Released B0 date,
                      scene archive unavailable
                    </td>
                  </tr>
                ))}
                {filteredEpochs.length === 0 && !visibleDates.length ? (
                  <tr>
                    <td
                      colSpan={isAdvanced ? 6 : 4}
                      className="py-6 text-center text-xs text-muted"
                    >
                      No observation dates match &ldquo;{search}&rdquo;.
                    </td>
                  </tr>
                ) : (
                  filteredEpochs.map((ep) => (
                    <tr key={ep.date} className="hover:bg-ink/[0.025]">
                      <td className="whitespace-nowrap py-3 pr-4 font-mono font-medium text-ink tabular-nums">
                        {ep.date} · Delhi NCR
                      </td>
                      {isAdvanced && (
                        <td className="py-3 pr-4 font-mono text-ink tabular-nums">
                          {ep.absolute_orbit}
                        </td>
                      )}
                      <td className="py-3 pr-4 font-mono text-[11px]">
                        {isAdvanced ? (
                          <>
                            <div className="text-ink">{ep.burst_1}</div>
                            <div className="text-muted">{ep.burst_2}</div>
                          </>
                        ) : (
                          <div className="text-soft">
                            Sentinel-1 Track 27 · 2 verified strips ({ep.date})
                          </div>
                        )}
                      </td>
                      <td className="py-3 pr-4 text-[11px] text-accent">
                        {isAdvanced
                          ? "Downloaded · Aligned · Paired"
                          : "Verified & Included"}
                      </td>
                      <td className="whitespace-nowrap py-3 pr-4 text-right font-mono tabular-nums text-ink">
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
          <div className="overflow-x-auto border-y border-ink/[0.08]">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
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
              <tbody className="divide-y divide-ink/[0.05]">
                {filteredInventories.length === 0 ? (
                  <tr>
                    <td
                      colSpan={7}
                      className="py-6 text-center text-xs text-muted"
                    >
                      No city coverage records match your filter.
                    </td>
                  </tr>
                ) : (
                  filteredInventories.map((row) => (
                    <tr
                      key={`${row.city}-${row.provider}-${row.direction}-${row.track}`}
                      className="hover:bg-ink/[0.025]"
                    >
                      <td className="py-3 pr-4 font-medium text-ink">
                        {row.city}
                      </td>
                      <td className="py-3 pr-4 font-mono text-ink">
                        {row.provider}
                      </td>
                      <td className="py-3 pr-4 text-soft">{row.direction}</td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-ink">
                        {row.track}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-ink">
                        {row.unique_dates}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-muted">
                        {row.burst_records}
                      </td>
                      <td className="py-3 font-mono text-[11px] text-muted">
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
          <div className="max-h-[500px] overflow-auto border-y border-ink/[0.08]">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 z-10 border-b border-ink/[0.08] bg-canvas text-[11px] font-medium text-muted">
                <tr>
                  <th className="py-3 pr-4">City</th>
                  <th className="py-3 pr-4">Archive</th>
                  <th className="py-3 pr-4">Track</th>
                  <th className="py-3 pr-4">Previous Date</th>
                  <th className="py-3 pr-4">Next Date</th>
                  <th className="py-3 text-right">Days Apart</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink/[0.05]">
                {filteredGaps.length === 0 ? (
                  <tr>
                    <td
                      colSpan={6}
                      className="py-6 text-center text-xs text-muted"
                    >
                      No pass-gap records match your filter.
                    </td>
                  </tr>
                ) : (
                  filteredGaps.map((g, idx) => (
                    <tr
                      key={`${g.city}-${g.track}-${g.earlier}-${idx}`}
                      className="hover:bg-ink/[0.025]"
                    >
                      <td className="py-3 pr-4 text-ink">{g.city}</td>
                      <td className="py-3 pr-4 font-mono text-ink">
                        {g.provider}
                      </td>
                      <td className="py-3 pr-4 font-mono text-ink">
                        {g.track} {g.direction}
                      </td>
                      <td className="py-3 pr-4 font-mono text-ink">
                        {g.earlier}
                      </td>
                      <td className="py-3 pr-4 font-mono text-ink">
                        {g.later}
                      </td>
                      <td className="py-3 text-right font-mono tabular-nums text-accent">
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
        {tab === "aux" && frames.length === 0 && (
          <Empty>No matching frames.</Empty>
        )}
        {tab === "aux" && (
          <div className="space-y-8 pt-2">
            <div className="grid grid-cols-1 gap-8 rounded-xl border border-ink/[0.08] bg-panel p-6 md:grid-cols-2">
              <div>
                <h3 className="text-xs font-semibold text-ink">
                  Supporting Reference Files (Delhi NCR Pilot)
                </h3>
                <dl className="mt-3 divide-y divide-ink/[0.06] text-xs">
                  <AuxRow
                    label="Elevation Model (DEM)"
                    value="Copernicus GLO-30 (3996×2232 px · 35.68 MB)"
                  />
                  <AuxRow
                    label="Sensor Calibration"
                    value="S1A_AUX_CAL (626 KB official radar tone file)"
                  />
                  <AuxRow
                    label="Satellite Flight Paths"
                    value="61 Precise Orbit .EOF files (269.00 MB · verified)"
                  />
                  <AuxRow
                    label="Map Grid & Units"
                    value={`EPSG:${ph04.crsEpsg} (UTM Zone 43N) · ${ph04.units}`}
                  />
                </dl>
              </div>
              <div>
                <h3 className="text-xs font-semibold text-ink">
                  Scientific File Types Explained
                </h3>
                <dl className="mt-3 divide-y divide-ink/[0.06] text-xs">
                  <AuxRow
                    label="Aligned Radar Images"
                    value="ENVI binary grids (25,389×2,847 · 552 MiB/date)"
                  />
                  <AuxRow
                    label="Interferograms"
                    value="GeoTIFF complex maps (949×2,821 @ 9×3 averaging)"
                  />
                  <AuxRow
                    label="Unwrapped Phase Maps"
                    value="Float rasters + XML headers (10.71 MB/pair)"
                  />
                  <AuxRow
                    label="Final Movement Maps"
                    value="GeoTIFF + HDF5 velocity grids (from MintPy)"
                  />
                </dl>
              </div>
            </div>

            <div className="overflow-x-auto border-y border-ink/[0.08]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
                  <tr>
                    <th className="py-3 pr-4">City</th>
                    <th className="py-3 pr-4">COMET-LiCSAR Reference Frame</th>
                    <th className="py-3 pr-4">City Area Covered</th>
                    <th className="py-3 pr-4 text-right">Available Products</th>
                    <th className="py-3 pr-4 text-right">Time Span</th>
                    <th className="py-3">How It Helps</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink/[0.05]">
                  {frames.map((f) => (
                    <tr key={f.frame} className="hover:bg-ink/[0.025]">
                      <td className="py-3 pr-4 font-medium text-ink">
                        {f.city}
                      </td>
                      <td className="py-3 pr-4 font-mono text-accent">
                        {f.frame}
                      </td>
                      <td className="py-3 pr-4 text-ink">
                        {f.full_aoi ? "Complete" : "Partial"}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-ink">
                        {f.portal_products}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono tabular-nums text-soft">
                        {f.portal_max_network_years} yr
                      </td>
                      <td className="py-3 text-muted">
                        External comparison archive (B2)
                      </td>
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
      <dt className="text-muted">{label}</dt>
      <dd className="text-right font-mono text-[11px] text-ink">{value}</dd>
    </div>
  );
}
