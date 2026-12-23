"use client";

import { contextNotes, contextSources } from "@/lib/scientific-context";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { PLAIN_GLOSSARY } from "@/lib/glossary";
import {
  Eyebrow,
  SectionHeader,
  StatusIndicator,
  SubtleNote,
} from "@/components/ui/badge";
import { useReadingMode } from "@/lib/mode-context";
import { CaveatBlock } from "@/components/ui/caveat-block";
import type { StageStatus } from "@/lib/data/types";

const WORKSTREAMS = [
  {
    ws: "WS-A",
    owner: "Sohan",
    reviewer: "TBD",
    modules: "MOD-01–04, Runner Core",
    focus:
      "Settings validation, runtime/memory logging, radar data downloads, ISCE2 image alignment, and city setup.",
  },
  {
    ws: "WS-B",
    owner: "Yash Mishra",
    reviewer: "TBD",
    modules: "MOD-05, MOD-06, Sweeps",
    focus:
      "SBAS image pair networks, interferograms, SNAPHU/tophu phase unwrapping, MintPy ground speed maps, and multi-city runs.",
  },
  {
    ws: "WS-C",
    owner: "Saksham",
    reviewer: "TBD",
    modules: "MOD-08",
    focus:
      "Quality rule calibration, baseline vs. shortcut error scoring, published hotspot checks, and groundwater/GPS audits.",
  },
  {
    ws: "WS-D",
    owner: "Shivani",
    reviewer: "TBD",
    modules: "MOD-09, Final Checks",
    focus:
      "Shareable GeoTIFF maps, speed-vs-accuracy charts, groundwater/NISAR overlays, integration tests, and documentation.",
  },
];

const MILESTONES: {
  id: string;
  name: string;
  status: StageStatus;
  note: string;
}[] = [
  {
    id: "M1–M3",
    name: "CPU Setup, 2-Date Test & 61-Date Download",
    status: "Completed",
    note: "Installed CPU-only pipeline and downloaded/checksum-verified all 61 Delhi Sentinel-1 dates",
  },
  {
    id: "M4",
    name: "Full 61-Date Delhi Baseline Run",
    status: "Completed",
    note: "Finished in 7.69 hours across 934,462 usable points; peak sinking rate -87.26 mm/yr along radar beam",
  },
  {
    id: "M5–M6",
    name: "Bottleneck Analysis & Quality Rules Locked",
    status: "Completed",
    note: "Hotspots matched Garg et al. (2022) (-83.92 mm/yr); SNAPHU was 47.58% of runtime; quality limits locked",
  },
  {
    id: "M7",
    name: "Controlled D3 Gate Sweeps & 4-Point Scaling (Delhi NCR)",
    status: "Completed",
    note: "0/9 tested D3 shortcuts pass locked DEC-12 gate (D3-001..007 & D3-009 tophu_icu FAIL; D3-008 collapsed to 0.0% conncomp intersection across first 10 pairs); 4-pt B0 scaling compiled (T~N^0.7654)",
  },
  {
    id: "M8",
    name: "Cross-City Portability & Multi-Proxy B2 Checks (Delhi, Ahmedabad, Kolkata)",
    status: "Completed",
    note: "Delhi B2 COMET-LiCSAR and groundwater context (Grade B). Ahmedabad and Kolkata full B0 releases cover 58 and 61 dates respectively (Grade C).",
  },
  {
    id: "M9–M10",
    name: "Public Deliverables, GeoTIFFs, Verification & Closure",
    status: "Completed",
    note: "Delhi baseline GeoTIFFs (ph04-b0-delhi-v1), PDF brief, CSV/STAC exports, INT-4 hygiene gate, and PH-07/PH-08 evidence suites verified and archived",
  },
];

const DECISIONS = [
  {
    id: "DEC-01",
    status: "CONFIRMED",
    text: "Study computational cost vs. map quality using one shared configurable CPU pipeline (D3).",
  },
  {
    id: "DEC-02",
    status: "CONFIRMED",
    text: "Focus first on three Indian cities: Delhi NCR, Kolkata, and Ahmedabad (easy to add more via settings files).",
  },
  {
    id: "DEC-03/04",
    status: "CONFIRMED",
    text: "Runs strictly on standard laptop CPUs—expensive graphics cards (GPUs) are not required.",
  },
  {
    id: "DEC-05/06",
    status: "CONFIRMED",
    text: "Uses public European Sentinel-1 radar; NISAR satellite data stays an optional overlay.",
  },
  {
    id: "DEC-07",
    status: "CONFIRMED",
    text: "Always measure an un-optimised full baseline (B0) before claiming any shortcut speeds up processing.",
  },
  {
    id: "DEC-09",
    status: "CONFIRMED",
    text: "Processing stack: ASF download -> ISCE2 alignment -> SNAPHU/tophu unwrapping -> MintPy ground speeds.",
  },
  {
    id: "DEC-10",
    status: "CONFIRMED",
    text: "Southwest Delhi NCR pilot uses 61 dates (2021–2022) on Pass 27 (Ascending) anchored to a verified building point.",
  },
  {
    id: "DEC-11",
    status: "CONFIRMED",
    text: "Reports ground movement strictly along the satellite radar beam (Line-of-Sight mm/yr).",
  },
  {
    id: "DEC-12",
    status: "CONFIRMED",
    text: "Locks minimum accuracy rules before testing shortcuts (map match >= 0.90, hotspot match >= 0.85, error <= 6.69 mm/yr).",
  },
  {
    id: "DEC-15",
    status: "CONFIRMED",
    text: "Locks baseline settings (48-day window, 200 m orbit limit, 9×3 averaging, SNAPHU unwrapping).",
  },
  {
    id: "DEC-17/18",
    status: "CONFIRMED",
    text: "Records module ownership and the accepted M1 verification exception. Reviewer assignments remain TBD.",
  },
  {
    id: "DEC-19",
    status: "CONFIRMED",
    text: "Adjusted Delhi comparison location 154.8 m NW to [28.61864, 77.03276] so all 230 image pairs stay connected.",
  },
  {
    id: "DEC-20",
    status: "CONFIRMED",
    text: "Assigns Ahmedabad and Kolkata staging & processing execution to WS-B (Yash) with WS-C (Saksham) auditing.",
  },
];

export function ProjectInfoView() {
  const { isAdvanced } = useReadingMode();
  const [decFilter, setDecFilter] = useState<"ALL" | "CONFIRMED" | "PROPOSED">(
    "ALL",
  );
  const visibleDecisions = DECISIONS.filter(
    (d) => decFilter === "ALL" || d.status === decFilter,
  );

  return (
    <div className="max-w-6xl space-y-8">
      {/* Editorial Header */}
      <section className="space-y-2.5">
        <Eyebrow>Methodology · Research notes</Eyebrow>
        <h1 className="font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
          How the measurements work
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
        </details>
        <p className="text-muted text-sm leading-relaxed">
          Dhara-Drishti uses Sentinel-1 radar to measure movement along the
          satellite’s line of sight. A single CPU pipeline compares conventional
          processing with lower-cost experiments. All three cities have released
          B0 LOS velocity products. Ahmedabad and Kolkata remain Grade C. Both
          failed the B1 literature check at extreme peaks and lack independent
          WS-C review.
        </p>
        <div className="flex flex-wrap gap-2 pt-3">
          {[
            ["Research design", "DOC01_PROJECT_DEFINITION"],
            ["System architecture", "DOC02_SYSTEM_ARCHITECTURE"],
            ["Validation rules", "EVALUATION_PROTOCOL"],
            ["Data sources", "DATA_AND_RESEARCH"],
            ["Decision log", "DECISION_LOG"],
          ].map(([name, file]) => (
            <a
              key={file}
              className="control"
              href={`https://github.com/YashMishra9/Dhara--Drishti/blob/main/docs/${file}.md`}
            >
              {name} ↗
            </a>
          ))}
        </div>
      </section>

      {/* Open Editorial 3-Column Explainer Band */}
      <section className="grid grid-cols-1 divide-y divide-ink/[0.08] border-y border-ink/[0.08] md:grid-cols-3 md:divide-x md:divide-y-0">
        <div className="space-y-2 py-5 md:pr-6">
          <h2 className="text-base font-semibold text-ink">
            1. Why Land Subsidence Matters
          </h2>
          <p className="text-xs leading-relaxed text-muted">
            {PLAIN_GLOSSARY.landSubsidence.summary} Over years, centimeters of
            yearly settling can quietly strain foundations, pipes, roads, and
            stormwater drains across fast-growing urban zones.
          </p>
        </div>
        <div className="space-y-2 py-5 md:px-6">
          <h2 className="text-sm font-semibold text-ink">
            2. How Satellite Radar Helps
          </h2>
          <p className="text-xs leading-relaxed text-muted">
            <strong className="font-medium text-ink">
              {PLAIN_GLOSSARY.sar.term}
            </strong>{" "}
            from{" "}
            <strong className="font-medium text-ink">
              {PLAIN_GLOSSARY.sentinel1.term}
            </strong>{" "}
            sees through clouds on fixed repeat orbits (12-day spacing in our
            2021–2022 Delhi study; nominal 6-day repeat restored post-June 2026
            via Sentinel-1C/1D). Comparing two passes builds an{" "}
            <strong className="font-medium text-ink">Interferogram</strong>{" "}
            whose <strong className="font-medium text-ink">Coherence</strong>{" "}
            shows where buildings and roads return a clean signal.
          </p>
        </div>
        <div className="space-y-2 py-5 md:pl-6">
          <h2 className="text-sm font-semibold text-ink">
            3. From Pairs to Speed Maps
          </h2>
          <p className="text-xs leading-relaxed text-muted">
            <strong className="font-medium text-ink">Phase Unwrapping</strong>{" "}
            converts wave cycles into continuous surface measurements, and{" "}
            <strong className="font-medium text-ink">
              {PLAIN_GLOSSARY.sbas.term}
            </strong>{" "}
            combines 230 pairs inside{" "}
            <strong className="font-medium text-ink">
              {PLAIN_GLOSSARY.mintpy.term}
            </strong>{" "}
            to measure yearly movement rates.
          </p>
        </div>
      </section>

      {/* Aligned Stack + Limitations Editorial Split */}
      <section className="grid grid-cols-1 gap-10 lg:grid-cols-2">
        <div className="space-y-3">
          <SectionHeader title="4. Core Open-Source Tools We Use" />
          <dl className="divide-y divide-ink/[0.06] border-t border-ink/[0.06] text-xs">
            <StackRow
              stage="Satellite Download"
              tool="asf_search · burst2safe"
            />
            <StackRow stage="Image Alignment" tool="ISCE2 2.6.3 (topsStack)" />
            <StackRow
              stage="Phase Unwrapping"
              tool="SNAPHU 2.0.7 / tophu 0.2.1"
            />
            <StackRow
              stage="Movement Speeds & Maps"
              tool="MintPy 1.6.4 · GDAL 3.10"
            />
          </dl>
        </div>

        <div className="space-y-4">
          <SectionHeader title="5. What It Can &amp; Cannot Do Today" />
          <ul className="space-y-3.5 text-xs leading-relaxed text-soft">
            <li className="border-l-2 border-accent pl-4">
              <strong className="font-semibold text-ink">
                Not Real-Time (Archival 2021–2022 12-Day Stack; 6-Day Repeat
                Restored 2026):
              </strong>{" "}
              Our Delhi NCR dataset spans 61 dates in 2021–2022 at nominal
              12-day spacing, while ESA restored Sentinel-1C/1D 6-day repeat
              globally on 24 June 2026. Multi-year InSAR is a historical
              planning tool, not a real-time alert system.
            </li>
            <li className="border-l-2 border-accent pl-4">
              <strong className="font-semibold text-ink">
                Measured Along the Radar Beam (LOS):
              </strong>{" "}
              Single-pass data measures motion along the satellite&apos;s angled
              view rather than strict vertical sinking until an
              opposite-direction pass is also combined.
            </li>
            <li className="border-l-2 border-accent pl-4">
              <strong className="font-semibold text-ink">
                No 2021–2022 Ground GPS Calibration:
              </strong>{" "}
              The local public GPS station (
              <span className="font-mono text-ink">DELH</span>) only started
              sharing data in late 2023, so 2021–2022 rates are supported by
              groundwater wells and prior published studies rather than direct
              GPS calibration.
            </li>
          </ul>
        </div>
      </section>

      {/* Fixed Non-Collapsible Caveats + Attribution */}
      <CaveatBlock />

      {/* Open Data & Boundary Attribution */}
      <section className="rounded-xl border border-ink/[0.08] bg-panel p-6">
        <SectionHeader
          eyebrow="Licensing & Attribution"
          title="Open Scientific &amp; Boundary Data Sources"
        />
        <dl className="mt-4 divide-y divide-ink/[0.06] text-xs">
          <StackRow
            stage="Copernicus Sentinel-1 IW SLC"
            tool="ESA / Alaska Satellite Facility (Open Terms)"
          />
          <StackRow
            stage="NCR District Boundaries"
            tool="geoBoundaries IND ADM2 (ODbL-1.0)"
          />
          <StackRow
            stage="Delhi Municipal Wards"
            tool="DataMeet Municipal Data (CC-BY-SA-2.5-IN)"
          />
          <StackRow
            stage="Elevation Model"
            tool="Copernicus DEM GLO-30 & NASA SRTM"
          />
        </dl>
      </section>

      {/* Workstreams & Decision Log: Advanced Mode Only (Report §6.3) */}
      {isAdvanced && (
        <>
          {/* Workstreams Table */}
          <section className="space-y-5 border-t border-ink/[0.08] pt-10">
            <SectionHeader
              eyebrow="Project Team &amp; Responsibilities"
              title="Who Builds &amp; Reviews Each Part"
              subtitle="Clear ownership across the four student research tracks (WS-A through WS-D)"
            />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
                  <tr>
                    <th className="py-2.5 pr-4">Track</th>
                    <th className="py-2.5 pr-4">Lead</th>
                    <th className="py-2.5 pr-4">Code Modules</th>
                    <th className="py-2.5 pr-4">Responsibilities</th>
                    <th className="py-2.5">Reviewer</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink/[0.05]">
                  {WORKSTREAMS.map((w) => (
                    <tr key={w.ws}>
                      <td className="py-3.5 pr-4 font-mono font-semibold text-accent">
                        {w.ws}
                      </td>
                      <td className="py-3.5 pr-4 font-medium text-ink">
                        {w.owner}
                      </td>
                      <td className="py-3.5 pr-4 font-mono text-[11px] text-ink">
                        {w.modules}
                      </td>
                      <td className="max-w-md py-3.5 pr-4 leading-relaxed text-muted">
                        {w.focus}
                      </td>
                      <td className="py-3.5 text-soft">{w.reviewer}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Milestones & Decision Registry */}
          <section className="grid grid-cols-1 gap-10 border-t border-ink/[0.08] pt-10 lg:grid-cols-2">
            <div>
              <SectionHeader title="Implementation Milestones (M1 – M10)" />
              <div className="mt-4 divide-y divide-ink/[0.06]">
                {MILESTONES.map((m) => (
                  <div
                    key={m.id}
                    className="flex items-start justify-between gap-4 py-3.5 text-xs"
                  >
                    <div>
                      <div className="flex items-baseline gap-2">
                        <span className="font-mono text-[11px] text-accent">
                          {m.id}
                        </span>
                        <span className="font-medium text-ink">{m.name}</span>
                      </div>
                      <p className="mt-1 text-[11px] leading-relaxed text-muted">
                        {m.note}
                      </p>
                    </div>
                    <StatusIndicator
                      status={m.status}
                      className="shrink-0 pt-0.5"
                    />
                  </div>
                ))}
              </div>
            </div>

            <div>
              <SectionHeader
                title="Decision Log Summary"
                action={
                  <div className="flex gap-1 rounded-full border border-ink/[0.08] bg-panel p-1">
                    {(["ALL", "CONFIRMED", "PROPOSED"] as const).map((f) => (
                      <button
                        key={f}
                        type="button"
                        onClick={() => setDecFilter(f)}
                        aria-pressed={decFilter === f}
                        className={cn(
                          "rounded-full px-3 py-1 text-[11px] transition-colors",
                          decFilter === f
                            ? "bg-accent font-semibold text-canvas"
                            : "text-muted hover:text-ink",
                        )}
                      >
                        {f === "ALL"
                          ? "All"
                          : f === "CONFIRMED"
                            ? "Confirmed"
                            : "Proposed"}
                      </button>
                    ))}
                  </div>
                }
              />
              <div
                tabIndex={0}
                role="region"
                aria-label="Decision register"
                className="mt-4 max-h-[390px] divide-y divide-ink/[0.06] overflow-y-auto pr-1"
              >
                {visibleDecisions.length === 0 ? (
                  <p className="py-6 text-xs text-muted">
                    No pending proposals right now—all logged architecture
                    choices above are confirmed.
                  </p>
                ) : (
                  visibleDecisions.map((d) => (
                    <div key={d.id} className="py-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold text-accent">
                          {d.id}
                        </span>
                        <span className="font-mono text-[11px] text-muted">
                          {d.status}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] leading-relaxed text-soft">
                        {d.text}
                      </p>
                    </div>
                  ))
                )}
              </div>
            </div>
          </section>
        </>
      )}

      <SubtleNote>
        This website is a standalone presentation layer over verified project
        outputs inside <span className="font-mono text-ink">frontend/</span>,
        keeping the core scientific Python pipeline (
        <span className="font-mono text-ink">src/dhara_drishti/*</span>) and
        processing runs completely untouched.
      </SubtleNote>
    </div>
  );
}

function StackRow({ stage, tool }: { stage: string; tool: string }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3">
      <dt className="text-muted">{stage}</dt>
      <dd className="font-mono text-ink">{tool}</dd>
    </div>
  );
}
