"use client";

import { useCallback, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import { PLAIN_GLOSSARY } from "@/lib/glossary";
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
        e.secondary_date.includes(q)
    );
  }, [network.edges, search]);

  const activePair =
    network.edges.find((e) => e.pair_id === selectedPairId) ?? network.edges[0];
  const isAnchorWithImages = activePair.pair_id === previews.meta.pair_id;
  const [inspectorView, setInspectorView] = useState<{
    activeLayer: string;
    compareMode: boolean;
  }>({ activeLayer: "wrapped", compareMode: false });

  const handleInspectorChange = useCallback(
    (next: { activeLayer: string; compareMode: boolean }) => {
      setInspectorView(next);
    },
    []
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
        <Eyebrow>RADAR PAIR IMAGES &amp; SATELLITE PAIR EXPLORER</Eyebrow>
        <h1 className="font-display text-2xl font-extrabold uppercase tracking-tight text-white sm:text-3xl">
          SENTINEL-1 INTERFEROMETRY
        </h1>
        <p className="text-sm leading-relaxed text-[#9a9c93]">
          Inspect a real <strong className="font-medium text-white" title={PLAIN_GLOSSARY.interferogram.summary}>Interferogram</strong> (an
          image comparing two radar passes to spot ground changes),{" "}
          <strong className="font-medium text-white" title={PLAIN_GLOSSARY.coherence.summary}>Coherence</strong> (how reliably the radar
          signal matched between dates), and{" "}
          <strong className="font-medium text-white" title={PLAIN_GLOSSARY.phaseUnwrapping.summary}>Phase Unwrapping</strong> (turning repeating
          wave cycles into a smooth movement map) across all {network.nPairs} Delhi NCR pairs.
        </p>
      </section>

      {/* Open Editorial 3-Column Educational Band (No nested box clutter) */}
      <section className="grid grid-cols-1 divide-y divide-white/[0.08] border-y border-white/[0.08] md:grid-cols-3 md:divide-x md:divide-y-0">
        <div className="py-4 md:pr-6">
          <div className="text-xs font-semibold text-white">1. Interferogram (Wrapped Phase)</div>
          <p className="mt-1 text-xs leading-relaxed text-[#9a9c93]">
            Repeating phase bands between <span className="font-mono text-[#e5e6df]">2021-01-03</span>{" "}
            and <span className="font-mono text-[#e5e6df]">2021-01-15</span>. Tighter color bands
            mark stronger surface distance or height differences.
          </p>
        </div>
        <div className="py-4 md:px-6">
          <div className="text-xs font-semibold text-white">2. Coherence (Signal Quality)</div>
          <p className="mt-1 text-xs leading-relaxed text-[#9a9c93]">
            Shows where the radar beam bounced back steadily. Bright green/yellow blocks mark
            rooftops and roads; dark purple patches scatter over fields.
          </p>
        </div>
        <div className="py-4 md:pl-6">
          <div className="text-xs font-semibold text-white">3. Unwrapped Phase</div>
          <p className="mt-1 text-xs leading-relaxed text-[#9a9c93]">
            Stitches repeating wave cycles into a smooth relative shift map before MintPy stacks all
            230 pairs into multi-year speeds.
          </p>
        </div>
      </section>

      {/* Main Optical Gallery + Right Metadata & Pair Rail */}
      <section className="rounded-2xl border border-white/[0.08] bg-[#181916] p-5 sm:p-7">
        <div className="grid grid-cols-1 gap-8 xl:grid-cols-12">
          <div className="xl:col-span-8">
            <RasterInspector
              layers={previews.layers}
              pairId={previews.meta.pair_id}
              radarShape={previews.meta.radar_shape}
              validPixels={previews.meta.valid_pixels}
              medianCoh={previews.meta.cor_median}
              onViewStateChange={handleInspectorChange}
            />
          </div>

          <aside className="space-y-6 border-t border-white/[0.08] pt-6 xl:col-span-4 xl:border-l xl:border-t-0 xl:pl-8 xl:pt-0">
            <div>
              <div className="flex items-baseline justify-between gap-2 border-b border-white/[0.08] pb-2.5">
                <h2 className="text-sm font-semibold text-white">Pair of Satellite Observations</h2>
                <CopyChip value={activePair.pair_id} />
              </div>

              <dl className="mt-3 divide-y divide-white/[0.06] text-xs">
                <div className="flex justify-between py-2.5">
                  <dt className="text-[#8e9088]">Time between observations</dt>
                  <dd className="font-mono text-white">{activePair.temporal_baseline_days} days</dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt
                    title="Smaller orbit shift keeps geometric distortion low when comparing two radar images."
                    className="text-[#8e9088]"
                  >
                    Difference in satellite position
                  </dt>
                  <dd className="font-mono text-[#f5c527]">
                    {activePair.perp_baseline_m.toFixed(2)} m
                  </dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="text-[#8e9088]">Satellite pass &amp; radar beam</dt>
                  <dd className="font-mono text-[#e5e6df]">Pass 27 (Asc) · IW2 · VV</dd>
                </div>
                {isAdvanced && (
                  <>
                    <div className="flex justify-between py-2.5">
                      <dt className="text-[#8e9088]">Radar burst strips</dt>
                      <dd className="font-mono text-[#e5e6df]">027_056011 + 027_056012</dd>
                    </div>
                    <div className="flex justify-between py-2.5">
                      <dt className="text-[#8e9088]">Pixel averaging &amp; check window</dt>
                      <dd className="font-mono text-[#e5e6df]">9 × 3 · 5 × 5 px</dd>
                    </div>
                  </>
                )}
              </dl>

              {!isAnchorWithImages && (
                <SubtleNote tone="warning" className="mt-3">
                  The preview image remains on our verified reference pair{" "}
                  <span className="font-mono">20210103_20210115</span> while letting you browse
                  exact timing and orbit offsets for all {network.nPairs} network pairs.
                </SubtleNote>
              )}
            </div>

            <div className="space-y-3 border-t border-white/[0.08] pt-5">
              <div className="flex items-baseline justify-between">
                <h2 className="text-sm font-semibold text-white">
                  SBAS Observation Pairs ({network.nPairs})
                </h2>
                <span
                  title="All 60 transition intervals across 61 dates stay connected in one continuous network."
                  className="font-mono text-[11px] text-[#8e9088]"
                >
                  {network.matrixRank}/60 linked
                </span>
              </div>

              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#7e8078]" />
                <input
                  id="pair-filter"
                  name="pairFilter"
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search date (YYYYMMDD)..."
                  className="w-full rounded-full border border-white/[0.1] bg-[#121311] py-2 pl-9 pr-4 font-mono text-xs text-white placeholder:text-[#6e7068] focus:border-[#f5c527] focus:outline-none"
                />
              </div>

              <div className="max-h-[290px] overflow-y-auto border-y border-white/[0.08]">
                <table className="w-full text-left font-mono text-[11px]">
                  <thead className="sticky top-0 border-b border-white/[0.08] bg-[#191a17] text-[10px] text-[#8e9088]">
                    <tr>
                      <th className="py-2 pr-2 font-medium">Date Pair</th>
                      <th className="py-2 pr-2 text-right font-medium">Days Apart</th>
                      <th className="py-2 text-right font-medium">Orbit Shift</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.04]">
                    {filteredPairs.length === 0 ? (
                      <tr>
                        <td colSpan={3} className="py-6 text-center font-sans text-xs text-[#8e9088]">
                          No satellite observation pairs match &ldquo;{search}&rdquo;. Try a date like 20210103.
                        </td>
                      </tr>
                    ) : (
                      filteredPairs.map((edge) => {
                        const selected = edge.pair_id === activePair.pair_id;
                        const isAnchor = edge.pair_id === previews.meta.pair_id;
                        return (
                          <tr
                            key={edge.pair_id}
                            onClick={() => setSelectedPairId(edge.pair_id)}
                            className={
                              selected
                                ? "cursor-pointer bg-white/[0.07] text-white"
                                : "cursor-pointer text-[#9a9c93] hover:bg-white/[0.03] hover:text-white"
                            }
                          >
                            <td className="py-2 pr-2">
                              <span>{edge.pair_id}</span>
                              {isAnchor && (
                                <span className="ml-2 font-sans text-[10px] text-[#f5c527]">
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
    accepted.reduce((acc, p) => acc + (p.correlation ?? 0), 0) / Math.max(1, accepted.length);

  return (
    <section
      aria-label="Coregistration alignment quality check windows"
      className="space-y-4 border-t border-white/[0.08] pt-10"
    >
      <div className="max-w-3xl space-y-1.5">
        <Eyebrow>ISCE2 IMAGE ALIGNMENT QUALITY CHECK</Eyebrow>
        <h2 className="font-display text-lg font-bold uppercase tracking-tight text-white sm:text-xl">
          Sub-Pixel Radar Alignment Verification (236 Check Windows)
        </h2>
        <p className="text-xs leading-relaxed text-[#9a9c93]">
          Internal quality control verifying that consecutive Sentinel-1 images align to sub-pixel
          precision before interferograms are computed ({accepted.length} of{" "}
          {residualOffsets.length} windows passed correlation ≥ 0.35, mean match{" "}
          <span className="font-mono text-white">{meanCorr.toFixed(4)}</span>).
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 rounded-[22px] border border-white/[0.08] bg-[#191a17] p-5 text-xs sm:grid-cols-4">
        <div>
          <div className="text-[#8e9088]">Check Windows Sampled</div>
          <div className="mt-1 font-mono text-lg font-semibold text-white">
            {residualOffsets.length}
          </div>
        </div>
        <div>
          <div className="text-[#8e9088]">Passed (corr ≥ 0.35)</div>
          <div className="mt-1 font-mono text-lg font-semibold text-[#6ed491]">
            {accepted.length}
          </div>
        </div>
        <div>
          <div className="text-[#8e9088]">Mean Signal Correlation</div>
          <div className="mt-1 font-mono text-lg font-semibold text-white">
            {meanCorr.toFixed(4)}
          </div>
        </div>
        <div>
          <div className="text-[#8e9088]">Role in Pipeline</div>
          <div className="mt-1 text-[#b7b9b2]">Internal MOD-04 QC (not ground movement)</div>
        </div>
      </div>
    </section>
  );
}
