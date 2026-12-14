import Link from "next/link";
import { ArrowRight, MapPin } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import { PLAIN_GLOSSARY } from "@/lib/glossary";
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
          <Eyebrow>SATELLITE GROUND MONITORING · PILOT: SOUTHWEST DELHI NCR</Eyebrow>
          <h1 className="mt-4 font-display text-3xl font-extrabold uppercase leading-[1.06] tracking-tight text-white sm:text-5xl">
            LAND SUBSIDENCE
            <br />
            FROM SPACE
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-sm leading-relaxed text-[#b7b9b2] sm:text-base">
            Tracking where Indian cities are slowly sinking using{" "}
            <strong className="font-medium text-white">Sentinel-1</strong>{" "}
            <strong className="font-medium text-white">
              InSAR (Interferometric Synthetic Aperture Radar)
            </strong>{" "}
            on ordinary laptop CPUs. Every step of our full baseline run (
            <span className="font-mono text-white">B0</span>) is timed before testing faster
            settings across Delhi NCR, Kolkata, and Ahmedabad.
          </p>

          <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/interferometry"
              className="inline-flex items-center gap-2 rounded-full bg-[#f5c527] px-6 py-3 text-xs font-bold text-[#121311] transition-colors hover:bg-[#ffd647]"
            >
              <span>Inspect Radar Images</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              href="/deformation"
              className="inline-flex items-center gap-2 rounded-full border border-white/[0.14] bg-[#232420] px-6 py-3 text-xs font-semibold text-white transition-colors hover:border-[#f5c527]/50"
            >
              <span>Explore Ground Movement Map</span>
            </Link>
          </div>
        </div>

        {/* Sculpted Bento Product Showcase */}
        <div className="relative z-10 mt-10 grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Left Plum Stratum Tile */}
          <div className="flex flex-col justify-between rounded-[22px] border border-white/[0.08] bg-[#362930]/85 p-5 lg:col-span-3">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-widest text-[#e5c2d1]">
                Satellite Observation Dates
              </div>
              <div className="mt-3 font-mono text-3xl font-semibold tabular-nums text-white">
                {ph04.epochCount}
                <span className="ml-1.5 text-sm font-normal text-[#d4bac6]">dates</span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-[#d4bac6]">
                122 Sentinel-1 radar strips (18.73 GB) collected over 2021–2022 with no gaps longer
                than 12 days.
              </p>
            </div>
            <div className="mt-5">
              <Link
                href="/data"
                className="inline-flex rounded-full bg-white px-4 py-1.5 text-[11px] font-semibold text-[#121311] transition-colors hover:bg-[#f5c527]"
              >
                Browse All 61 Dates
              </Link>
            </div>
          </div>

          {/* Center Product Preview Bezel (Real Coherence Imagery + Stage Bar Sparkline) */}
          <div className="rounded-[22px] border border-white/[0.12] bg-[#1f201d]/95 p-5 shadow-2xl lg:col-span-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
              <span className="text-xs font-medium text-white">
                First Image Pair · 2021-01-03 vs 2021-01-15
              </span>
              <span
                title={PLAIN_GLOSSARY.coherence.summary}
                className="font-mono text-[11px] text-[#f5c527]"
              >
                0.5064 signal consistency
              </span>
            </div>

            <div className="mt-4 grid grid-cols-1 items-center gap-5 sm:grid-cols-12">
              <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-[#0c0d0b] sm:col-span-7">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src="/previews/cor_20210103_20210115.png"
                  alt="Signal consistency (Coherence) preview across Southwest Delhi NCR"
                  className="h-36 w-full object-contain"
                />
              </div>

              <div className="space-y-3 sm:col-span-5">
                <div>
                  <div className="text-[11px] text-[#8e9088]">Full Baseline CPU Runtime</div>
                  <div className="mt-0.5 font-mono text-2xl font-semibold tabular-nums text-white">
                    7h 41.6m
                  </div>
                  <div className="text-[11px] text-[#9a9c93]">4.64 GB peak RAM · 934k points</div>
                </div>

                {/* Mini bar chart showing relative processing duration per step */}
                <div
                  title="Relative time taken by the main processing steps (tallest bar = Phase Unwrapping)."
                  className="flex h-14 items-end gap-1.5 pt-2"
                >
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
            <div
              title={PLAIN_GLOSSARY.sbas.summary}
              className="rounded-[22px] border border-white/[0.08] bg-[#2d382b]/90 p-5"
            >
              <div className="text-[11px] font-semibold uppercase tracking-widest text-[#b8deb0]">
                SBAS Image Pairs
              </div>
              <div className="mt-2 font-mono text-2xl font-semibold tabular-nums text-white">
                {network.nPairs} <span className="text-xs font-normal text-[#b8deb0]">pairs</span>
              </div>
              <p className="mt-1 text-xs text-[#c7dec2]">
                Combines closely spaced observations ({network.matrixRank}/{network.requiredRank}{" "}
                dates linked, {network.triangleCount} check loops) to track gradual movement.
              </p>
            </div>

            <div className="rounded-[22px] border border-white/[0.08] bg-[#2a3138]/95 p-5">
              <div className="text-[11px] font-semibold uppercase tracking-widest text-[#b6cad9]">
                Unwrapping Speed Check
              </div>
              <div className="mt-2 font-mono text-2xl font-semibold tabular-nums text-white">
                30.3× <span className="text-xs font-normal text-[#b6cad9]">faster option</span>
              </div>
              <p className="mt-1 text-xs text-[#c2d0db]">
                Tested SNAPHU vs tophu methods on real radar pairs ({" "}
                <span className="font-mono">r=0.9999</span> map agreement).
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
          <Eyebrow>VERIFIED SATELLITE IMAGES · FIRST DELHI IMAGE PAIR</Eyebrow>
          <h2 className="mt-3 font-display text-2xl font-extrabold uppercase leading-tight tracking-tight text-white sm:text-4xl">
            BUILT FOR ORDINARY CPUS,
            <br />
            GROUNDED IN RADAR PHYSICS
          </h2>
        </div>

        {/* 4 Masked Raster Modality Tiles */}
        <div className="mx-auto grid max-w-4xl grid-cols-2 items-center gap-5 sm:grid-cols-4">
          <Link
            href="/deformation"
            className="group flex aspect-square flex-col items-center justify-center rounded-[28px] bg-[#f5c527] p-5 text-center text-[#121311] transition-transform hover:-translate-y-1"
          >
            <MapPin className="h-9 w-9 stroke-[2.2]" />
            <span className="mt-3 font-display text-xs font-extrabold uppercase">
              Ground
              <br />
              Movement Map
            </span>
          </Link>

          <Link
            href="/interferometry"
            className="group relative aspect-square overflow-hidden rounded-[28px] border border-white/[0.1] bg-[#0b0c0a] transition-transform hover:-translate-y-1"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/int_20210103_20210115.png"
              alt="Interferogram comparing two Sentinel-1 radar observations"
              className="h-full w-full object-cover opacity-90 transition-opacity group-hover:opacity-100"
            />
            <span className="absolute bottom-2.5 left-3 rounded-full bg-[#121311]/90 px-2.5 py-0.5 font-mono text-[10px] text-white">
              Interferogram
            </span>
          </Link>

          <Link
            href="/experiments"
            className="group flex aspect-square flex-col items-center justify-center rounded-full border border-white/[0.12] bg-[#1a1b18] p-5 text-center transition-transform hover:-translate-y-1 hover:border-[#f5c527]/50"
          >
            <span className="font-mono text-2xl font-semibold text-[#f5c527]">B0</span>
            <span className="mt-1.5 text-xs font-medium text-white">Speed &amp; Quality</span>
            <span className="mt-0.5 font-mono text-[10px] text-[#8e9088]">Benchmarks</span>
          </Link>

          <Link
            href="/interferometry"
            className="group relative aspect-square overflow-hidden rounded-[28px] border border-white/[0.1] bg-[#0b0c0a] transition-transform hover:-translate-y-1"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/unw_20210103_20210115.png"
              alt="Unwrapped phase image showing continuous ground shift values"
              className="h-full w-full object-cover opacity-90 transition-opacity group-hover:opacity-100"
            />
            <span className="absolute bottom-2.5 left-3 rounded-full bg-[#121311]/90 px-2.5 py-0.5 font-mono text-[10px] text-white">
              Unwrapped Phase
            </span>
          </Link>
        </div>

        {/* Scientific Reality & Validation Disclosures */}
        <div className="grid grid-cols-1 gap-8 border-t border-white/[0.08] pt-8 lg:grid-cols-2">
          <div className="space-y-3">
            <h3 className="text-base font-semibold text-white">
              Why Track Land Subsidence in Indian Cities?
            </h3>
            <p className="text-sm leading-relaxed text-[#9a9c93]">
              <strong>{PLAIN_GLOSSARY.landSubsidence.term}:</strong>{" "}
              {PLAIN_GLOSSARY.landSubsidence.summary} Unlike Europe where{" "}
              <strong>Sentinel-1</strong> radar passes every 6 days, Indian cities are imaged roughly
              every <span className="font-mono text-[#e5e6df]">12 days</span> by a single satellite
              with occasional missing passes. Dhara-Drishti times every step of our full baseline on
              ordinary CPUs first, so faster, cheaper mapping settings can be compared honestly.
            </p>
          </div>

          <div className="space-y-3">
            <SubtleNote>
              <strong>Current Verified Progress:</strong> The 61-date Delhi NCR baseline (
              <span className="font-mono">B0</span>) finished in 7.69 hours of computing time (peak
              sinking rate -87.26 mm/yr along the radar beam, quiet-zone noise{" "}
              <span className="font-mono">3.824 mm/yr</span>, matching the published Kapashera
              hotspot). Six faster test settings (<span className="font-mono">D3-001..006</span>; top
              trade-offs <span className="font-mono">D3-004, D3-002, D3-005</span>) and early stack
              size scaling (<span className="font-mono">N=15, 30</span>) are also measured.
            </SubtleNote>
            <SubtleNote tone="warning">
              <strong>How to Read These Measurements:</strong> Speeds are measured along the
              satellite&apos;s angled radar beam (<strong>Line-of-Sight</strong>, in{" "}
              <span className="font-mono">mm/yr</span>), where negative numbers mean ground moving
              away (sinking). Direction agrees with <span className="font-mono">15</span> Central
              Ground Water Board wells and <span className="font-mono">Garg et al. (2022)</span>,
              though the local GPS station (<span className="font-mono">DELH</span>) had no
              2021–2022 data—so results are research-grade, not real-time or GPS-calibrated alerts.
            </SubtleNote>
          </div>
        </div>

        {/* Verified Publication Outputs */}
        <div className="grid grid-cols-1 gap-6 border-t border-white/[0.08] pt-8 lg:grid-cols-3">
          <div className="overflow-hidden rounded-[22px] border border-white/[0.08] bg-[#191a17] p-4">
            <div className="mb-1 text-xs font-semibold text-white">
              Ground Movement Rate &amp; Uncertainty (Delhi NCR)
            </div>
            <p className="mb-2.5 text-[11px] text-[#8e9088]">
              Shows yearly speed along the radar beam (negative = sinking), uncertainty, and step
              timing.
            </p>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/delhi_ncr_B0_deformation.png"
              alt="Delhi NCR baseline ground movement rate along radar beam, uncertainty, and stage timing"
              className="w-full rounded-xl bg-white"
            />
          </div>
          <div className="overflow-hidden rounded-[22px] border border-white/[0.08] bg-[#191a17] p-4">
            <div className="mb-1 text-xs font-semibold text-white">
              Processing Time vs. Accuracy Trade-Off
            </div>
            <p className="mb-2.5 text-[11px] text-[#8e9088]">
              Compares faster experiment settings (left = faster) against how closely they match
              the full baseline.
            </p>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/cost_quality_pareto.png"
              alt="Speed versus map accuracy trade-off across Delhi NCR experiment tests"
              className="w-full rounded-xl bg-white"
            />
          </div>
          <div className="overflow-hidden rounded-[22px] border border-white/[0.08] bg-[#191a17] p-4">
            <div className="mb-1 text-xs font-semibold text-white">
              Comparison With Groundwater Wells (10 Sites)
            </div>
            <p className="mb-2.5 text-[11px] text-[#8e9088]">
              Checks whether sinking satellite zones line up with areas where groundwater tables are
              dropping.
            </p>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/x2_cgwb_overlay.png"
              alt="Delhi NCR groundwater well level trends overlaid on satellite movement map"
              className="w-full rounded-xl bg-white"
            />
          </div>
        </div>
      </section>
    </div>
  );
}
