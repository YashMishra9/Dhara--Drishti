"use client";

import { useCallback, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import { CopyChip } from "@/components/ui/copy-chip";
import { Eyebrow, SubtleNote } from "@/components/ui/badge";
import { useReadingMode } from "@/lib/mode-context";
import { CaveatBlock } from "@/components/ui/caveat-block";
import { RasterInspector } from "@/components/interferometry/raster-inspector";
import { UnwrapComparison } from "@/components/interferometry/unwrap-comparison";
import { usePublishPageContext } from "@/lib/chat/chat-context";

export default function InterferometryPage() {
  const { isAdvanced } = useReadingMode();
  const { previews, network, benchmarks } = dharaClient.getInterferometry();
  const [search, setSearch] = useState("");
  const [selectedPairId, setSelectedPairId] = useState(previews.meta.pair_id);

  const filteredPairs = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return network.edges;
    return network.edges.filter(
      (e) =>
        e.pair_id.toLowerCase().includes(q) ||
        e.primary_date.includes(q) ||
        e.secondary_date.includes(q),
    );
  }, [network.edges, search]);

  const activePair =
    network.edges.find((e) => e.pair_id === selectedPairId) ?? network.edges[0];
  const isAnchorWithImages = activePair.pair_id === previews.meta.pair_id;
  const [inspectorView, setInspectorView] = useState<{
    activeLayer: string;
    compareMode: boolean;
  }>({ activeLayer: "wrapped", compareMode: true });

  const handleInspectorChange = useCallback(
    (next: { activeLayer: string; compareMode: boolean }) => {
      setInspectorView(next);
    },
    [],
  );

  usePublishPageContext("/interferometry", {
    pageTitle: "Sentinel-1 Interferometry",
    summary: `Viewing interferogram stage (${inspectorView.activeLayer}) and pair ${activePair.pair_id} (${activePair.temporal_baseline_days}d gap).`,
    activePair: {
      pairId: activePair.pair_id,
      temporalDays: activePair.temporal_baseline_days,
      perpBaselineM: activePair.perp_baseline_m,
      activeLayer: inspectorView.activeLayer,
      compareMode: inspectorView.compareMode,
    },
  });

  return (
    <div className="space-y-10">
      {/* Editorial Section Header */}
      <section className="max-w-3xl space-y-2">
        <Eyebrow>Delhi NCR · Sentinel-1</Eyebrow>
        <h1 className="font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
          Radar interferometry
        </h1>
        <p className="text-sm leading-relaxed text-muted">
          Explore the {network.nPairs}-pair network. The image viewer uses the
          archived 3–15 January 2021 pair. Other pairs have timing and orbit
          metadata only.
        </p>
      </section>

      {/* Main Optical Gallery + Right Metadata & Pair Rail */}
      <section className="rounded-xl border border-ink/[0.08] bg-panel p-5 sm:p-7">
        <div className="grid grid-cols-1 gap-8 xl:grid-cols-12">
          <div className="min-w-0 xl:col-span-8">
            <RasterInspector
              layers={previews.layers}
              pairId={previews.meta.pair_id}
              radarShape={previews.meta.radar_shape}
              validPixels={previews.meta.valid_pixels}
              medianCoh={previews.meta.cor_median}
              onViewStateChange={handleInspectorChange}
            />
          </div>

          <aside className="min-w-0 space-y-6 border-t border-ink/[0.08] pt-6 xl:col-span-4 xl:border-l xl:border-t-0 xl:pl-8 xl:pt-0">
            <div>
              <div className="flex items-baseline justify-between gap-2 border-b border-ink/[0.08] pb-2.5">
                <h2 className="text-sm font-semibold text-ink">
                  Pair of Satellite Observations
                </h2>
                <CopyChip value={activePair.pair_id} />
              </div>

              <dl className="mt-3 divide-y divide-ink/[0.06] text-xs">
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">Time between observations</dt>
                  <dd className="font-mono text-ink">
                    {activePair.temporal_baseline_days} days
                  </dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt
                    title="Smaller orbit shift keeps geometric distortion low when comparing two radar images."
                    className="text-muted"
                  >
                    Difference in satellite position
                  </dt>
                  <dd className="font-mono text-accent">
                    {activePair.perp_baseline_m.toFixed(2)} m
                  </dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">
                    Satellite pass &amp; radar beam
                  </dt>
                  <dd className="font-mono text-ink">
                    Pass 27 (Asc) · IW2 · VV
                  </dd>
                </div>
                {isAdvanced && (
                  <>
                    <div className="flex justify-between py-2.5">
                      <dt className="text-muted">Radar burst strips</dt>
                      <dd className="font-mono text-ink">
                        027_056011 + 027_056012
                      </dd>
                    </div>
                    <div className="flex justify-between py-2.5">
                      <dt className="text-muted">
                        Pixel averaging &amp; check window
                      </dt>
                      <dd className="font-mono text-ink">9 × 3 · 5 × 5 px</dd>
                    </div>
                  </>
                )}
              </dl>

              {!isAnchorWithImages && (
                <SubtleNote tone="warning" className="mt-3">
                  The preview image remains on our verified reference pair{" "}
                  <span className="font-mono">20210103_20210115</span> while
                  letting you browse exact timing and orbit offsets for all{" "}
                  {network.nPairs} network pairs.
                </SubtleNote>
              )}
            </div>

            <div className="space-y-3 border-t border-ink/[0.08] pt-5">
              <div className="flex items-baseline justify-between">
                <h2 className="text-sm font-semibold text-ink">
                  SBAS Observation Pairs ({network.nPairs})
                </h2>
                <span
                  title="All 60 transition intervals across 61 dates stay connected in one continuous network."
                  className="font-mono text-[11px] text-muted"
                >
                  {network.matrixRank}/60 linked
                </span>
              </div>

              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-muted" />
                <input
                  aria-label="Search observation pairs"
                  id="pair-filter"
                  name="pairFilter"
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search date (YYYYMMDD)..."
                  className="w-full rounded-full border border-ink/[0.1] bg-canvas py-2 pl-9 pr-4 font-mono text-xs text-ink placeholder:text-muted focus:border-accent focus:outline-none"
                />
              </div>

              <div className="max-h-[290px] overflow-y-auto border-y border-ink/[0.08]">
                <table className="w-full text-left font-mono text-[11px]">
                  <thead className="sticky top-0 border-b border-ink/[0.08] bg-panel text-[11px] text-muted">
                    <tr>
                      <th className="py-2 pr-2 font-medium">Date Pair</th>
                      <th className="py-2 pr-2 text-right font-medium">
                        Days Apart
                      </th>
                      <th className="py-2 text-right font-medium">
                        Orbit Shift
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink/[0.04]">
                    {filteredPairs.length === 0 ? (
                      <tr>
                        <td
                          colSpan={3}
                          className="py-6 text-center font-sans text-xs text-muted"
                        >
                          No satellite observation pairs match &ldquo;{search}
                          &rdquo;. Try a date like 20210103.
                        </td>
                      </tr>
                    ) : (
                      filteredPairs.map((edge) => {
                        const selected = edge.pair_id === activePair.pair_id;
                        const isAnchor = edge.pair_id === previews.meta.pair_id;
                        return (
                          <tr
                            key={edge.pair_id}
                            tabIndex={0}
                            aria-selected={selected}
                            onKeyDown={(e) => {
                              if (e.key === "Enter")
                                setSelectedPairId(edge.pair_id);
                            }}
                            onClick={() => setSelectedPairId(edge.pair_id)}
                            className={
                              selected
                                ? "cursor-pointer bg-ink/[0.07] text-ink"
                                : "cursor-pointer text-muted hover:bg-ink/[0.03] hover:text-ink"
                            }
                          >
                            <td className="py-2 pr-2">
                              <span>{edge.pair_id}</span>
                              {isAnchor && (
                                <span className="ml-2 font-sans text-[11px] text-accent">
                                  preview
                                </span>
                              )}
                            </td>
                            <td className="py-2 pr-2 text-right tabular-nums">
                              {edge.temporal_baseline_days}d
                            </td>
                            <td className="py-2 text-right tabular-nums">
                              {edge.perp_baseline_m.toFixed(1)}m
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </aside>
        </div>
      </section>
      {/* Open Editorial 3-Column Educational Band (No nested box clutter) */}
      <section className="grid grid-cols-1 divide-y divide-ink/[0.08] border-y border-ink/[0.08] md:grid-cols-3 md:divide-x md:divide-y-0">
        <div className="py-4 md:pr-6">
          <div className="text-xs font-semibold text-ink">
            1. Interferogram (Wrapped Phase)
          </div>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            Repeating phase bands between{" "}
            <span className="font-mono text-ink">2021-01-03</span> and{" "}
            <span className="font-mono text-ink">2021-01-15</span>. Tighter
            color bands mark stronger surface distance or height differences.
          </p>
        </div>
        <div className="py-4 md:px-6">
          <div className="text-xs font-semibold text-ink">
            2. Coherence (Signal Quality)
          </div>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            Shows where the radar beam bounced back steadily. Bright
            green/yellow blocks mark rooftops and roads; dark purple patches
            scatter over fields.
          </p>
        </div>
        <div className="py-4 md:pl-6">
          <div className="text-xs font-semibold text-ink">
            3. Unwrapped Phase
          </div>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            Stitches repeating wave cycles into a smooth relative shift map
            before MintPy stacks all 230 pairs into multi-year speeds.
          </p>
        </div>
      </section>

      <p className="text-sm text-muted">
        Phase differences can include atmosphere and terrain. Displacement is
        estimated across many pairs along the satellite line of sight. The
        uncertainty layer describes the fitted rate’s standard error, separate
        from coherence.
      </p>

      <UnwrapComparison
        realPair={benchmarks.realPair}
        syntheticScaling={benchmarks.syntheticScaling}
      />

      {/* Coregistration Alignment QC Chips (Advanced Mode Technical Detail) */}
      {isAdvanced && <AlignmentQcSection />}

      <CaveatBlock />
    </div>
  );
}

function AlignmentQcSection() {
  const { residualOffsets } = dharaClient.getInterferometry();
  const accepted = residualOffsets.filter((p) => p.accepted);
  const meanCorr =
    accepted.reduce((acc, p) => acc + (p.correlation ?? 0), 0) /
    Math.max(1, accepted.length);

  return (
    <section
      aria-label="Coregistration alignment quality check windows"
      className="space-y-4 border-t border-ink/[0.08] pt-10"
    >
      <div className="max-w-3xl space-y-1.5">
        <Eyebrow>ISCE2 IMAGE ALIGNMENT QUALITY CHECK</Eyebrow>
        <h2 className="font-display text-lg font-bold uppercase tracking-tight text-ink sm:text-xl">
          Sub-Pixel Radar Alignment Verification (236 Check Windows)
        </h2>
        <p className="text-xs leading-relaxed text-muted">
          Internal quality control verifying that consecutive Sentinel-1 images
          align to sub-pixel precision before interferograms are computed (
          {accepted.length} of {residualOffsets.length} windows passed
          correlation ≥ 0.35, mean match{" "}
          <span className="font-mono text-ink">{meanCorr.toFixed(4)}</span>).
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 rounded-xl border border-ink/[0.08] bg-panel p-5 text-xs sm:grid-cols-4">
        <div>
          <div className="text-muted">Check Windows Sampled</div>
          <div className="mt-1 font-mono text-lg font-semibold text-ink">
            {residualOffsets.length}
          </div>
        </div>
        <div>
          <div className="text-muted">Passed (corr ≥ 0.35)</div>
          <div className="mt-1 font-mono text-lg font-semibold text-accent">
            {accepted.length}
          </div>
        </div>
        <div>
          <div className="text-muted">Mean Signal Correlation</div>
          <div className="mt-1 font-mono text-lg font-semibold text-ink">
            {meanCorr.toFixed(4)}
          </div>
        </div>
        <div>
          <div className="text-muted">Role in Pipeline</div>
          <div className="mt-1 text-soft">
            Internal MOD-04 QC (not ground movement)
          </div>
        </div>
      </div>
    </section>
  );
}
