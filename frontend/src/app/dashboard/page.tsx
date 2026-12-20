import { Overview, PilotRecord } from "@/components/dashboard/overview";
import { DeformationWorkspace } from "@/components/deformation/deformation-workspace";
import Link from "next/link";
import { MapPin } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import { PLAIN_GLOSSARY } from "@/lib/glossary";
import { PipelineFlow } from "@/components/dashboard/pipeline-flow";
import { Ph04ExperimentPanel } from "@/components/dashboard/ph04-experiment-panel";
import { Eyebrow, SubtleNote } from "@/components/ui/badge";
import { ModeOnly } from "@/components/ui/mode-gate";
import { CaveatBlock } from "@/components/ui/caveat-block";

export default function DashboardPage() {
  const { ph04, stages, network } = dharaClient.getOverview();

  const { cities, delhiB0Raster } = dharaClient.getDeformation();
  return (
    <div className="space-y-8">
      <Overview cities={cities} raster={delhiB0Raster} pairs={network.nPairs} />
      <DeformationWorkspace cities={cities} delhiB0Raster={delhiB0Raster} />
      <PilotRecord>
        <div className="border-t border-ink/10 pt-8">
          <p className="kicker mb-4">Delhi NCR · Processing record</p>
          <Ph04ExperimentPanel ph04={ph04} />
        </div>

        {/* 8-STAGE INTERACTIVE WORKFLOW */}
        <PipelineFlow stages={stages} />

        <section className="space-y-10">
          <div className="mx-auto max-w-3xl text-center">
            <Eyebrow>
              VERIFIED SATELLITE IMAGES · FIRST DELHI IMAGE PAIR
            </Eyebrow>
            <h2 className="mt-3 font-display text-2xl font-semibold leading-tight tracking-tight text-ink sm:text-4xl">
              BUILT FOR ORDINARY CPUS,
              <br />
              GROUNDED IN RADAR PHYSICS
            </h2>
          </div>

          {/* 4 Masked Raster Modality Tiles */}
          <div className="mx-auto grid max-w-4xl grid-cols-2 items-center gap-5 sm:grid-cols-4">
            <Link
              href="/deformation"
              className="group flex aspect-square flex-col items-center justify-center rounded-[28px] bg-accent p-5 text-center text-canvas transition-transform hover:-translate-y-1"
            >
              <MapPin className="h-9 w-9 stroke-[2.2]" />
              <span className="mt-3 font-display text-xs font-semibold">
                Ground
                <br />
                Movement Map
              </span>
            </Link>

            <Link
              href="/interferometry"
              className="group relative aspect-square overflow-hidden rounded-[28px] border border-ink/[0.1] bg-canvas transition-transform hover:-translate-y-1"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                loading="lazy"
                src="/previews/int_20210103_20210115.png"
                alt="Interferogram comparing two Sentinel-1 radar observations"
                className="h-full w-full object-cover opacity-90 transition-opacity group-hover:opacity-100"
              />
              <span className="absolute bottom-2.5 left-3 rounded-full bg-canvas/90 px-2.5 py-0.5 font-mono text-[11px] text-ink">
                Interferogram
              </span>
            </Link>

            <Link
              href="/experiments"
              className="group flex aspect-square flex-col items-center justify-center rounded-full border border-ink/[0.12] bg-panel p-5 text-center transition-transform hover:-translate-y-1 hover:border-accent/50"
            >
              <span className="font-mono text-2xl font-semibold text-accent">
                B0
              </span>
              <span className="mt-1.5 text-xs font-medium text-ink">
                Speed &amp; Quality
              </span>
              <span className="mt-0.5 font-mono text-[11px] text-muted">
                Benchmarks
              </span>
            </Link>

            <Link
              href="/interferometry"
              className="group relative aspect-square overflow-hidden rounded-[28px] border border-ink/[0.1] bg-canvas transition-transform hover:-translate-y-1"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                loading="lazy"
                src="/previews/unw_20210103_20210115.png"
                alt="Unwrapped phase image showing continuous ground shift values"
                className="h-full w-full object-cover opacity-90 transition-opacity group-hover:opacity-100"
              />
              <span className="absolute bottom-2.5 left-3 rounded-full bg-canvas/90 px-2.5 py-0.5 font-mono text-[11px] text-ink">
                Unwrapped Phase
              </span>
            </Link>
          </div>

          {/* Fixed Non-Collapsible Caveats (Report §6.4) */}
          <CaveatBlock />

          {/* Scientific Reality & Mode-Adapted Disclosures */}
          <div className="grid grid-cols-1 gap-8 border-t border-ink/[0.08] pt-8 lg:grid-cols-2">
            <div className="space-y-3">
              <h3 className="text-base font-semibold text-ink">
                Reproducible City-Scale Processing &amp; Cadence Reality
              </h3>
              <p className="text-sm leading-relaxed text-muted">
                <strong>{PLAIN_GLOSSARY.landSubsidence.term}:</strong>{" "}
                {PLAIN_GLOSSARY.landSubsidence.summary} While ESA&apos;s{" "}
                <strong>Sentinel-1C/1D</strong> constellation restored the
                nominal <span className="font-mono text-ink">6-day</span> global
                repeat on{" "}
                <strong className="font-medium text-ink">24 June 2026</strong>{" "}
                (updating the <span className="font-mono text-ink">12-day</span>{" "}
                single-satellite regime seen in our 2021–2022 archive), India
                still lacks open district-level CPU benchmarks that ship every
                deformation map with its compute cost, stable noise floor, and
                failure record.
              </p>
            </div>

            <div className="space-y-3">
              <ModeOnly mode="basic">
                <SubtleNote>
                  <strong>What Works Today:</strong> Our full 61-date Southwest
                  Delhi reference map finished cleanly on laptop hardware,
                  spotting concentrated sinking near the Kapashera–Bijwasan
                  corridor and steady uplift around Dwarka above the{" "}
                  <span className="font-mono">±3.82 mm/yr</span> noise limit.
                  All 9 faster or filtered shortcuts tested so far (
                  <span className="font-mono">D3-001..009</span>) failed our
                  strict accuracy check, so only full-detail reference outputs
                  are shown.
                </SubtleNote>
              </ModeOnly>
              <ModeOnly mode="advanced">
                <SubtleNote>
                  <strong>
                    Baseline Complete · Grade B Multi-Proxy · 0/9 D3 Pass Gate:
                  </strong>{" "}
                  The 61-date Delhi NCR baseline (
                  <span className="font-mono">B0</span>) finished in 7.69 h wall
                  time (<span className="font-mono">934,462</span> valid px,
                  peak <span className="font-mono">-87.26 mm/yr LOS</span>,
                  noise floor <span className="font-mono">3.824 mm/yr</span>).
                  All 9 tested shortcuts (
                  <span className="font-mono">D3-001..009</span>){" "}
                  <strong>FAIL</strong> the locked gate (including{" "}
                  <span className="font-mono">D3-009</span>{" "}
                  <span className="font-mono">tophu ICU</span>: -66.9% compute
                  but 34.0% coverage &amp; F1=0.151;{" "}
                  <span className="font-mono">D3-008</span> 0.0% mask survival);
                  4-point scaling (<span className="font-mono">N=15..61</span>)
                  measured <span className="font-mono">T ~ N^0.7654</span>.
                </SubtleNote>
                <SubtleNote tone="warning">
                  <strong>LOS &amp; External Checks:</strong> Motion reflects
                  Pass 27 ascending <strong>Line-of-Sight</strong> (
                  <span className="font-mono">mm/yr</span>), matching{" "}
                  <span className="font-mono">Garg et al. (2022)</span> (
                  <span className="font-mono">B1 PASS</span>), COMET-LiCSAR (
                  <span className="font-mono">B2 r=0.9748</span> across 526
                  blocks, RMSE <span className="font-mono">2.551 mm/yr</span>),
                  and <span className="font-mono">n=15</span> CGWB wells (
                  <span className="font-mono">r=-0.150</span>), with zero
                  2021–2022 <span className="font-mono">DELH</span> GNSS
                  overlap.
                </SubtleNote>
              </ModeOnly>
            </div>
          </div>

          {/* Verified Publication Outputs */}
          <div className="grid grid-cols-1 gap-6 border-t border-ink/[0.08] pt-8 lg:grid-cols-3">
            <div className="overflow-hidden rounded-xl border border-ink/[0.08] bg-panel p-4">
              <div className="mb-1 text-xs font-semibold text-ink">
                Ground Movement Rate &amp; Uncertainty (Delhi NCR)
              </div>
              <p className="mb-2.5 text-[11px] text-muted">
                Shows yearly speed along the radar beam (negative = sinking),
                uncertainty, and step timing.
              </p>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                loading="lazy"
                src="/previews/delhi_ncr_B0_deformation.png"
                alt="Delhi NCR baseline ground movement rate along radar beam, uncertainty, and stage timing"
                className="w-full rounded-xl bg-ink"
              />
            </div>
            <div className="overflow-hidden rounded-xl border border-ink/[0.08] bg-panel p-4">
              <div className="mb-1 text-xs font-semibold text-ink">
                Cost vs. Quality Evaluation (All Tested D3 FAIL Gate)
              </div>
              <p className="mb-2.5 text-[11px] text-muted">
                Shows runtime vs. agreement with B0 (D3-001..009 all failed
                locked F1 &ge; 0.85 or 85% coverage rules).
              </p>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                loading="lazy"
                src="/previews/cost_quality_pareto.png"
                alt="Speed versus map accuracy trade-off across Delhi NCR experiment tests"
                className="w-full rounded-xl bg-ink"
              />
            </div>
            <div className="overflow-hidden rounded-xl border border-ink/[0.08] bg-panel p-4">
              <div className="mb-1 text-xs font-semibold text-ink">
                Comparison With Groundwater Wells (10 Sites)
              </div>
              <p className="mb-2.5 text-[11px] text-muted">
                Checks whether sinking satellite zones line up with areas where
                groundwater tables are dropping.
              </p>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                loading="lazy"
                src="/previews/x2_cgwb_overlay.png"
                alt="Delhi NCR groundwater well level trends overlaid on satellite movement map"
                className="w-full rounded-xl bg-ink"
              />
            </div>
          </div>
        </section>
      </PilotRecord>
    </div>
  );
}
