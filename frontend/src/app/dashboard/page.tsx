import Link from "next/link";
import { ArrowRight, MapPin } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import { PipelineFlow } from "@/components/dashboard/pipeline-flow";
import { Ph04ExperimentPanel } from "@/components/dashboard/ph04-experiment-panel";
import { Eyebrow, SubtleNote } from "@/components/ui/badge";

export default function DashboardPage() {
  const { ph04, stages, network } = dharaClient.getOverview();

  const barPreview = ph04.stageMetrics
    .filter((m) => m.wallSec >= 30)
    .slice(0, 7)
    .map((m, idx) => ({
      label: `S${idx + 1}`,
      hPct: Math.max(18, Math.min(100, Math.round((m.wallSec / 8400) * 100))),
      highlight: idx === 4,
    }));

  return (
    <div className="space-y-16">
      {/* HERO SECTION: Inspired directly by Phenomenon Studio "THE MODERN WAY TO LIVE" composition */}
      <section className="relative overflow-hidden rounded-[32px] border border-white/[0.08] bg-[#161714] bg-olive-glow px-6 pt-12 pb-10 sm:px-10 lg:px-14 lg:pt-16">
        {/* Subtle Earth Elevation Contour Lines Silhouette */}
        <svg
          aria-hidden="true"
          viewBox="0 0 1200 420"
          fill="none"
          className="pointer-events-none absolute bottom-0 right-0 h-72 w-[780px] opacity-[0.16]"
        >
          <path
            d="M360 410C480 280 610 180 740 165C880 150 940 245 1060 220C1130 205 1175 155 1210 135"
            stroke="#f5c527"
            strokeWidth="1.8"
          />
          <path
            d="M420 410C540 295 650 215 765 205C890 194 940 280 1075 255C1140 242 1175 198 1210 182"
            stroke="#b5ea32"
            strokeWidth="1.4"
          />
          <path
            d="M490 410C600 315 695 250 795 244C910 237 955 310 1090 290C1150 280 1185 245 1210 230"
            stroke="#6ed491"
            strokeWidth="1.2"
          />
        </svg>

        {/* Centered Editorial Headline + Pill CTAs */}
        <div className="relative z-10 mx-auto max-w-3xl text-center">
          <Eyebrow>EYICPS#50 · DIRECTION D3 · PILOT SOUTHWEST DELHI NCR</Eyebrow>
          <h1 className="mt-4 font-display text-3xl font-extrabold uppercase leading-[1.06] tracking-tight text-white sm:text-5xl">
            ORBITAL RADAR
            <br />
            SUBSIDENCE MAPPING
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-sm leading-relaxed text-[#b7b9b2] sm:text-base">
            Mapping urban ground deformation under strict CPU budgets. Every Sentinel-1 processing
            stage is measured on commodity hardware against conventional baseline{" "}
            <span className="font-mono text-white">B0</span> across Delhi NCR, Kolkata, and
            Ahmedabad.
          </p>

          <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/interferometry"
              className="inline-flex items-center gap-2 rounded-full bg-[#f5c527] px-6 py-3 text-xs font-bold text-[#121311] transition-colors hover:bg-[#ffd647]"
            >
              <span>Inspect Real Interferograms</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              href="/deformation"
              className="inline-flex items-center gap-2 rounded-full border border-white/[0.14] bg-[#232420] px-6 py-3 text-xs font-semibold text-white transition-colors hover:border-[#f5c527]/50"
            >
              <span>Open Deformation Atlas</span>
            </Link>
          </div>
        </div>

        {/* Sculpted Bento Product Showcase (Homage to the Hero "Your space" Composition) */}
        <div className="relative z-10 mt-10 grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Left Plum Stratum Tile */}
          <div className="flex flex-col justify-between rounded-[22px] border border-white/[0.08] bg-[#362930]/85 p-5 lg:col-span-3">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-widest text-[#e5c2d1]">
                Sentinel-1 Bursts
              </div>
              <div className="mt-3 font-mono text-3xl font-semibold tabular-nums text-white">
                {ph04.epochCount}
                <span className="ml-1.5 text-sm font-normal text-[#d4bac6]">epochs</span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-[#d4bac6]">
                122 IW2 VV bursts · 18.73 GB staged SAFEs · Track 27 Ascending · 0 gaps &gt; 12d.
              </p>
            </div>
            <div className="mt-5">
              <Link
                href="/data"
                className="inline-flex rounded-full bg-white px-4 py-1.5 text-[11px] font-semibold text-[#121311] transition-colors hover:bg-[#f5c527]"
              >
                View 61-Epoch Manifest
              </Link>
            </div>
          </div>

          {/* Center Product Preview Bezel (Real Coherence Imagery + Stage Bar Sparkline) */}
          <div className="rounded-[22px] border border-white/[0.12] bg-[#1f201d]/95 p-5 shadow-2xl lg:col-span-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
              <span className="text-xs font-medium text-white">
                Anchor Observatory · 2021-01-03 × 2021-01-15
              </span>
              <span className="font-mono text-[11px] text-[#f5c527]">
                0.5064 median coh
              </span>
            </div>

            <div className="mt-4 grid grid-cols-1 items-center gap-5 sm:grid-cols-12">
              <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-[#0c0d0b] sm:col-span-7">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src="/previews/cor_20210103_20210115.png"
                  alt="Anchor Pair Spatial Coherence Preview"
                  className="h-36 w-full object-contain"
                />
              </div>

              <div className="space-y-3 sm:col-span-5">
                <div>
                  <div className="text-[11px] text-[#8e9088]">Completed B0 CPU Runtime</div>
                  <div className="mt-0.5 font-mono text-2xl font-semibold tabular-nums text-white">
                    7h 41.6m
                  </div>
                  <div className="text-[11px] text-[#9a9c93]">4.64 GB peak RSS · 934k px</div>
                </div>

                {/* Mini bar chart evoking the Easily hero golden-accent bar widget */}
                <div className="flex h-14 items-end gap-1.5 pt-2">
                  {barPreview.map((b) => (
                    <div
                      key={b.label}
                      className="flex h-full flex-1 flex-col justify-end"
                    >
                      <div
                        className={
                          b.highlight
                            ? "w-full rounded-sm bg-[#f5c527]"
                            : "w-full rounded-sm bg-[#353732]"
                        }
                        style={{ height: `${b.hPct}%` }}
                      />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* Right Stacked Sage & Slate Tiles */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-3 lg:grid-cols-1">
            <div className="rounded-[22px] border border-white/[0.08] bg-[#2d382b]/90 p-5">
              <div className="text-[11px] font-semibold uppercase tracking-widest text-[#b8deb0]">
                SBAS Network
              </div>
              <div className="mt-2 font-mono text-2xl font-semibold tabular-nums text-white">
                {network.nPairs} <span className="text-xs font-normal text-[#b8deb0]">pairs</span>
              </div>
              <p className="mt-1 text-xs text-[#c7dec2]">
                Rank {network.matrixRank}/{network.requiredRank} · {network.triangleCount} closed
                loops.
              </p>
            </div>

            <div className="rounded-[22px] border border-white/[0.08] bg-[#2a3138]/95 p-5">
              <div className="text-[11px] font-semibold uppercase tracking-widest text-[#b6cad9]">
                Unwrappers Benchmarked
              </div>
              <div className="mt-2 font-mono text-2xl font-semibold tabular-nums text-white">
                30.3× <span className="text-xs font-normal text-[#b6cad9]">ICU speedup</span>
              </div>
              <p className="mt-1 text-xs text-[#c2d0db]">
                SNAPHU B0 vs tophu ICU vs tophu+SNAPHU (<span className="font-mono">r=0.9999</span>).
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* CENTRAL PH-04 EXECUTION SECTION (Dribbble Slide 3 composition) */}
      <Ph04ExperimentPanel ph04={ph04} />

      {/* 8-STAGE INTERACTIVE WORKFLOW */}
      <PipelineFlow stages={stages} />

      {/* REAL SATELLITE MODALITIES & DISCLOSURES (Dribbble Slide 4 geometric mask showcase rhythm) */}
      <section className="space-y-10">
        <div className="mx-auto max-w-3xl text-center">
          <Eyebrow>VERIFIED OPTICAL PRODUCTS · PH-02 REAL PAIR</Eyebrow>
          <h2 className="mt-3 font-display text-2xl font-extrabold uppercase leading-tight tracking-tight text-white sm:text-4xl">
            BUILT FOR COMMODITY CPUS,
            <br />
            CALIBRATED TO SAR PHYSICS
          </h2>
        </div>

        {/* 4 Masked Raster Modality Tiles echoing Slide 4 rhythm */}
        <div className="mx-auto grid max-w-4xl grid-cols-2 items-center gap-5 sm:grid-cols-4">
          <Link
            href="/deformation"
            className="group flex aspect-square flex-col items-center justify-center rounded-[28px] bg-[#f5c527] p-5 text-center text-[#121311] transition-transform hover:-translate-y-1"
          >
            <MapPin className="h-9 w-9 stroke-[2.2]" />
            <span className="mt-3 font-display text-xs font-extrabold uppercase">
              Deformation
              <br />
              Atlas
            </span>
          </Link>

          <Link
            href="/interferometry"
            className="group relative aspect-square overflow-hidden rounded-[28px] border border-white/[0.1] bg-[#0b0c0a] transition-transform hover:-translate-y-1"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/int_20210103_20210115.png"
              alt="Wrapped Interferogram Phase"
              className="h-full w-full object-cover opacity-90 transition-opacity group-hover:opacity-100"
            />
            <span className="absolute bottom-2.5 left-3 rounded-full bg-[#121311]/90 px-2.5 py-0.5 font-mono text-[10px] text-white">
              Wrapped Phase
            </span>
          </Link>

          <Link
            href="/experiments"
            className="group flex aspect-square flex-col items-center justify-center rounded-full border border-white/[0.12] bg-[#1a1b18] p-5 text-center transition-transform hover:-translate-y-1 hover:border-[#f5c527]/50"
          >
            <span className="font-mono text-2xl font-semibold text-[#f5c527]">B0</span>
            <span className="mt-1.5 text-xs font-medium text-white">Cost &amp; Quality</span>
            <span className="mt-0.5 font-mono text-[10px] text-[#8e9088]">Ledger</span>
          </Link>

          <Link
            href="/interferometry"
            className="group relative aspect-square overflow-hidden rounded-[28px] border border-white/[0.1] bg-[#0b0c0a] transition-transform hover:-translate-y-1"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/unw_20210103_20210115.png"
              alt="Unwrapped Phase SNAPHU"
              className="h-full w-full object-cover opacity-90 transition-opacity group-hover:opacity-100"
            />
            <span className="absolute bottom-2.5 left-3 rounded-full bg-[#121311]/90 px-2.5 py-0.5 font-mono text-[10px] text-white">
              Unwrapped
            </span>
          </Link>
        </div>

        {/* Scientific Reality & Validation Disclosures */}
        <div className="grid grid-cols-1 gap-8 border-t border-white/[0.08] pt-8 lg:grid-cols-2">
          <div className="space-y-3">
            <h3 className="text-base font-semibold text-white">
              Research Motivation &amp; Indian SAR Reality
            </h3>
            <p className="text-sm leading-relaxed text-[#9a9c93]">
              Unlike European 6-day dual-satellite constellations or North American OPERA DISP-S1
              products, Indian cities are imaged on a single-satellite nominal{" "}
              <span className="font-mono text-[#e5e6df]">12-day</span> cadence with unrecoverable
              acquisition gaps, while validated NISAR L2 coverage began in late 2026. Dhara-Drishti
              measures every stage of the un-optimised baseline on commodity CPUs before any
              cost-reduction sweep runs.
            </p>
          </div>

          <div className="space-y-3">
            <SubtleNote>
              <strong>PH-04..06 Complete &amp; PH-07 In Progress:</strong> The 61-epoch Delhi NCR{" "}
              <span className="font-mono">B0</span> baseline completed in 7.69 h compute (peak
              -87.26 mm/yr LOS, B1 <span className="font-mono">PASS</span>,{" "}
              <span className="font-mono">sigma_stable = 3.824 mm/yr</span>); six{" "}
              <span className="font-mono">D3</span> sweeps (<span className="font-mono">D3-001..006</span>;
              Pareto: <span className="font-mono">D3-004, D3-002, D3-005</span>) and{" "}
              <span className="font-mono">B0-N15/N30</span> scaling (<span className="font-mono">T ~ N^0.7639</span>) are verified.
            </SubtleNote>
            <SubtleNote tone="warning">
              <strong>LOS &amp; Validation Grade B/C Caveat:</strong> All velocities report
              single-track ascending Path 27 Line-of-Sight (<span className="font-mono">mm/yr</span>
              ); <span className="font-mono">n = 15</span> time-matched CGWB wells and{" "}
              <span className="font-mono">Garg et al. (2022)</span> zones corroborate polarity,
              while UNR <span className="font-mono">DELH</span> GNSS has zero 2021–2022 overlap.
            </SubtleNote>
          </div>
        </div>

        {/* Verified PH-04 / PH-07 / PH-09 Publication Outputs */}
        <div className="grid grid-cols-1 gap-6 border-t border-white/[0.08] pt-8 lg:grid-cols-3">
          <div className="overflow-hidden rounded-[22px] border border-white/[0.08] bg-[#191a17] p-4">
            <div className="mb-2 text-xs font-semibold text-white">
              Delhi NCR B0 LOS Velocity &amp; Uncertainty (MOD-09)
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/delhi_ncr_B0_deformation.png"
              alt="Delhi NCR B0 LOS deformation velocity, formal uncertainty, and stage profile"
              className="w-full rounded-xl bg-white"
            />
          </div>
          <div className="overflow-hidden rounded-[22px] border border-white/[0.08] bg-[#191a17] p-4">
            <div className="mb-2 text-xs font-semibold text-white">
              PH-07 Paired Cost-vs-Quality Pareto Frontier
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/cost_quality_pareto.png"
              alt="PH-07 D3 Pareto cost-vs-quality trade-off across Delhi NCR sweeps"
              className="w-full rounded-xl bg-white"
            />
          </div>
          <div className="overflow-hidden rounded-[22px] border border-white/[0.08] bg-[#191a17] p-4">
            <div className="mb-2 text-xs font-semibold text-white">
              X2 Optional CGWB Groundwater Overlay (10 Wells)
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/x2_cgwb_overlay.png"
              alt="Delhi NCR X2 CGWB groundwater piezometer trend overlay"
              className="w-full rounded-xl bg-white"
            />
          </div>
        </div>
      </section>
    </div>
  );
}
