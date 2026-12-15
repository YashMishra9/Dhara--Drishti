import Link from "next/link";
import { ArrowRight, MapPin } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import { PLAIN_GLOSSARY } from "@/lib/glossary";
import { PipelineFlow } from "@/components/dashboard/pipeline-flow";
import { Ph04ExperimentPanel } from "@/components/dashboard/ph04-experiment-panel";
import { Eyebrow, SubtleNote } from "@/components/ui/badge";
import { ModeOnly } from "@/components/ui/mode-gate";
import { CaveatBlock } from "@/components/ui/caveat-block";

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
    <div className="space-y-12">
      {/* HERO SECTION: Clean workstation charcoal surface with subtle top elevation rule */}
      <section className="relative overflow-hidden rounded-2xl border border-white/[0.09] bg-[#161714] px-6 pt-9 pb-8 sm:px-10 lg:px-12 lg:pt-11">
        {/* Restrained Topographic Reference Contours */}
        <svg
          aria-hidden="true"
          viewBox="0 0 1200 420"
          fill="none"
          className="pointer-events-none absolute bottom-0 right-0 h-64 w-[720px] opacity-[0.08]"
        >
          <path
            d="M360 410C480 280 610 180 740 165C880 150 940 245 1060 220C1130 205 1175 155 1210 135"
            stroke="#f5c527"
            strokeWidth="1.5"
          />
          <path
            d="M420 410C540 295 650 215 765 205C890 194 940 280 1075 255C1140 242 1175 198 1210 182"
            stroke="#94a3b8"
            strokeWidth="1.2"
          />
        </svg>

        {/* Centered Editorial Headline + Action Bar */}
        <div className="relative z-10 mx-auto max-w-3xl text-center">
          <Eyebrow>SATELLITE GROUND MONITORING · PILOT: SOUTHWEST DELHI NCR</Eyebrow>
          <h1 className="mt-3 font-display text-3xl font-extrabold uppercase leading-[1.08] tracking-tight text-white sm:text-[42px]">
            LAND SUBSIDENCE FROM SPACE
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-relaxed text-[#b7b9b2] sm:text-[15px]">
            Tracking where Indian cities are slowly sinking using{" "}
            <strong className="font-medium text-white">Sentinel-1</strong>{" "}
            <strong className="font-medium text-white">
              InSAR (Interferometric Synthetic Aperture Radar)
            </strong>{" "}
            on ordinary laptop CPUs. Every step of our full baseline run (
            <span className="font-mono text-white">B0</span>) is timed before testing faster
            settings across Delhi NCR, Kolkata, and Ahmedabad.
          </p>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
            <Link
              href="/deformation"
              className="inline-flex items-center gap-2 rounded-full bg-[#f5c527] px-5 py-2.5 text-xs font-bold text-[#121311] transition-colors hover:bg-[#ffd647]"
            >
              <span>Explore Ground Movement Map</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              href="/interferometry"
              className="inline-flex items-center gap-2 rounded-full border border-white/[0.14] bg-[#20211d] px-5 py-2.5 text-xs font-semibold text-white transition-colors hover:border-[#f5c527]/50"
            >
              <span>Inspect Radar Images</span>
            </Link>
            <a
              href="/downloads/dhara_drishti_delhi_ncr_brief.pdf"
              download
              className="inline-flex items-center gap-2 rounded-full border border-white/[0.12] bg-[#191a17] px-4 py-2.5 text-xs font-medium text-[#d6d8cf] transition-colors hover:border-[#f5c527]/50 hover:text-white"
            >
              <span>Delhi Brief (PDF)</span>
            </a>
          </div>
        </div>

        {/* Unified Workstation Telemetry Strip + Center Pair Preview */}
        <div className="relative z-10 mt-8 grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="flex flex-col justify-between rounded-2xl border border-white/[0.08] border-t-2 border-t-[#f5c527]/80 bg-[#1b1c18] p-5 lg:col-span-3">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#9a9c93]">
                Satellite Observation Dates
              </div>
              <div className="mt-2.5 font-mono text-3xl font-semibold tabular-nums text-white">
                {ph04.epochCount}
                <span className="ml-1.5 text-sm font-normal text-[#8e9088]">dates</span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-[#9a9c93]">
                122 Sentinel-1 radar strips (18.73 GB) over 2021–2022 with zero gaps longer than 12
                days.
              </p>
            </div>
            <div className="mt-4">
              <Link
                href="/data"
                className="inline-flex items-center gap-1 text-xs font-medium text-[#f5c527] hover:underline"
              >
                <span>Browse Dates &amp; Downloads</span>
                <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-white/[0.1] bg-[#1b1c18] p-5 lg:col-span-6">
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
                  <div className="text-[11px] text-[#9a9c93]">4.64 GB peak RAM · 934,462 px</div>
                </div>

                <div
                  title="Relative time taken by the main processing steps (tallest bar = Phase Unwrapping)."
                  className="flex h-12 items-end gap-1.5 pt-1"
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

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-3 lg:grid-cols-1">
            <div
              title={PLAIN_GLOSSARY.sbas.summary}
              className="rounded-2xl border border-white/[0.08] border-t-2 border-t-[#6ed491]/70 bg-[#1b1c18] p-4"
            >
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#9a9c93]">
                SBAS Image Pairs
              </div>
              <div className="mt-1.5 font-mono text-2xl font-semibold tabular-nums text-white">
                {network.nPairs} <span className="text-xs font-normal text-[#8e9088]">pairs</span>
              </div>
              <p className="mt-1 text-xs text-[#9a9c93]">
                Links {network.matrixRank}/{network.requiredRank} dates with{" "}
                {network.triangleCount} closure loops.
              </p>
            </div>

            <div className="rounded-2xl border border-white/[0.08] border-t-2 border-t-sky-400/70 bg-[#1b1c18] p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#9a9c93]">
                1-Pair Unwrap Benchmark
              </div>
              <div className="mt-1.5 font-mono text-2xl font-semibold tabular-nums text-white">
                30.3× <span className="text-xs font-normal text-[#8e9088]">on 1 pair only</span>
              </div>
              <p className="mt-1 text-xs text-[#9a9c93]">
                <span className="font-mono text-[#e5e6df]">tophu ICU</span> vs{" "}
                <span className="font-mono text-[#e5e6df]">SNAPHU</span> (
                <span className="font-mono">r=0.9999</span>); full 230-pair speed untested.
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

        {/* Fixed Non-Collapsible Caveats (Report §6.4) */}
        <CaveatBlock />

        {/* Scientific Reality & Mode-Adapted Disclosures */}
        <div className="grid grid-cols-1 gap-8 border-t border-white/[0.08] pt-8 lg:grid-cols-2">
          <div className="space-y-3">
            <h3 className="text-base font-semibold text-white">
              Reproducible City-Scale Processing &amp; Cadence Reality
            </h3>
            <p className="text-sm leading-relaxed text-[#9a9c93]">
              <strong>{PLAIN_GLOSSARY.landSubsidence.term}:</strong>{" "}
              {PLAIN_GLOSSARY.landSubsidence.summary} While ESA&apos;s{" "}
              <strong>Sentinel-1C/1D</strong> constellation restored the nominal{" "}
              <span className="font-mono text-[#e5e6df]">6-day</span> global repeat on{" "}
              <strong className="font-medium text-white">24 June 2026</strong> (updating the{" "}
              <span className="font-mono text-[#e5e6df]">12-day</span> single-satellite regime seen in
              our 2021–2022 archive), India still lacks open district-level CPU benchmarks that ship
              every deformation map with its compute cost, stable noise floor, and failure record.
            </p>
          </div>

          <div className="space-y-3">
            <ModeOnly mode="basic">
              <SubtleNote>
                <strong>What Works Today:</strong> Our full 61-date Southwest Delhi reference map
                finished cleanly on laptop hardware, spotting concentrated sinking near the
                Kapashera–Bijwasan corridor and steady uplift around Dwarka above the{" "}
                <span className="font-mono">±3.82 mm/yr</span> noise limit. All 9 faster or
                filtered shortcuts tested so far (<span className="font-mono">D3-001..009</span>)
                failed our strict accuracy check, so only full-detail reference outputs are shown.
              </SubtleNote>
            </ModeOnly>
            <ModeOnly mode="advanced">
              <SubtleNote>
                <strong>Baseline Complete · Grade B Multi-Proxy · 0/9 D3 Pass Gate:</strong> The
                61-date Delhi NCR baseline (<span className="font-mono">B0</span>) finished in
                7.69 h CPU (<span className="font-mono">934,462</span> valid px, peak{" "}
                <span className="font-mono">-87.26 mm/yr LOS</span>, noise floor{" "}
                <span className="font-mono">3.824 mm/yr</span>). All 9 tested shortcuts (
                <span className="font-mono">D3-001..009</span>) <strong>FAIL</strong> the locked
                gate (including <span className="font-mono">D3-009</span>{" "}
                <span className="font-mono">tophu ICU</span>: -66.9% compute but 34.0% coverage &amp;
                F1=0.151; <span className="font-mono">D3-008</span> 0.0% mask survival); 4-point
                scaling (<span className="font-mono">N=15..61</span>) measured{" "}
                <span className="font-mono">T ~ N^0.7654</span>.
              </SubtleNote>
              <SubtleNote tone="warning">
                <strong>LOS &amp; External Checks:</strong> Motion reflects Pass 27 ascending{" "}
                <strong>Line-of-Sight</strong> (<span className="font-mono">mm/yr</span>), matching{" "}
                <span className="font-mono">Garg et al. (2022)</span> (<span className="font-mono">B1 PASS</span>),
                COMET-LiCSAR (<span className="font-mono">B2 r=0.9748</span> across 526 blocks, RMSE{" "}
                <span className="font-mono">2.551 mm/yr</span>), and <span className="font-mono">n=15</span>{" "}
                CGWB wells (<span className="font-mono">r=-0.150</span>), with zero 2021–2022{" "}
                <span className="font-mono">DELH</span> GNSS overlap.
              </SubtleNote>
            </ModeOnly>
          </div>
        </div>

        {/* Verified Publication Outputs */}
        <div className="grid grid-cols-1 gap-6 border-t border-white/[0.08] pt-8 lg:grid-cols-3">
          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#181916] p-4">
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
          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#181916] p-4">
            <div className="mb-1 text-xs font-semibold text-white">
              Cost vs. Quality Evaluation (All Tested D3 FAIL Gate)
            </div>
            <p className="mb-2.5 text-[11px] text-[#8e9088]">
              Shows runtime vs. agreement with B0 (D3-001..009 all failed locked F1 &ge; 0.85 or
              85% coverage rules).
            </p>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/previews/cost_quality_pareto.png"
              alt="Speed versus map accuracy trade-off across Delhi NCR experiment tests"
              className="w-full rounded-xl bg-white"
            />
          </div>
          <div className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#181916] p-4">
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
