"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { Eyebrow, SectionHeader, StatusIndicator, SubtleNote } from "@/components/ui/badge";
import type { StageStatus } from "@/lib/data/types";

const WORKSTREAMS = [
  {
    ws: "WS-A",
    owner: "Sohan",
    reviewer: "Yash Mishra (WS-B)",
    modules: "MOD-01, MOD-02, MOD-03, MOD-04, MOD-07 (runner core)",
    focus: "Config schemas, CPU telemetry profiler, ASF burst staging, ISCE2 topsStack wrapper, Kolkata/Ahmedabad onboarding.",
  },
  {
    ws: "WS-B",
    owner: "Yash Mishra",
    reviewer: "Sohan (WS-A)",
    modules: "MOD-05, MOD-06, MOD-07 (sweep.py)",
    focus: "SBAS network design, interferograms, SNAPHU/tophu wrappers, MintPy inversion, PH-04 execution & PH-07 sweeps.",
  },
  {
    ws: "WS-C",
    owner: "Saksham",
    reviewer: "Shivani (WS-D)",
    modules: "MOD-08",
    focus: "Spatial alignment, block averaging, B1 hotspot presets, GNSS/Grade C audits, quality_gate.yaml calibration & transfer matrix.",
  },
  {
    ws: "WS-D",
    owner: "Shivani",
    reviewer: "Saksham (WS-C)",
    modules: "MOD-09, Integration (INT-1 to INT-4)",
    focus: "UTM GeoTIFF cartography, cost-quality plots, X1/X2 optional overlays, integration gates, final doc audit & demo package.",
  },
];

const MILESTONES: { id: string; name: string; status: StageStatus; note: string }[] = [
  { id: "M1–M3", name: "CPU Env, 2-Epoch Smoke & 61-Epoch Staging", status: "Completed", note: "PR #19/#20/#22/#24 merged; 61/61 Delhi epochs SHA-256 staged" },
  { id: "M4", name: "PH-04 Full 61-Epoch B0 Execution", status: "Completed", note: "7.69h compute, 934,462 valid px, peak -87.26 mm/yr LOS, INT-2 PASSED" },
  { id: "M5–M6", name: "B0 Profiling, B1 Audit & DEC-12 Gate Lock", status: "Completed", note: "B1 PASS (-83.92 mm/yr), sigma_stable = 3.824 mm/yr, SNAPHU = 47.58% -> D3 locked" },
  { id: "M7", name: "Controlled D3 Budget Sweeps & Scaling (Delhi NCR)", status: "Running", note: "D3-001..006 evaluated (D3-004, D3-002, D3-005 Pareto) + B0-N15/N30 done (T~N^0.7639)" },
  { id: "M8", name: "Ahmedabad & Kolkata Multi-City Transfer", status: "Running", note: "DEC-20 accepted; DEMs/orbits/CGWB + PR #48 split_staging trace + PR #49 compiler" },
  { id: "M9–M10", name: "Multi-City Mapping, X2/X1 Overlays & Final Audit", status: "Running", note: "Delhi B0 GeoTIFF + 10-well X2 CGWB exported; full multi-city INT-4 follows M8" },
];

const DECISIONS = [
  { id: "DEC-01", status: "CONFIRMED", text: "D3 Budgeted Pipeline is primary direction over D1 (HyP3/LiCSAR only) and D2 (upfront Dolphin)." },
  { id: "DEC-02", status: "CONFIRMED", text: "Initial target cities: Delhi NCR, Kolkata, and Ahmedabad (config-extensible)." },
  { id: "DEC-03/04", status: "CONFIRMED", text: "Laptop-first CPU execution; dedicated CUDA/GPU is strictly NOT required." },
  { id: "DEC-05/06", status: "CONFIRMED", text: "Sentinel-1 InSAR is candidate engineering stack and NISAR is optional (X1 only)." },
  { id: "DEC-07", status: "CONFIRMED", text: "Conventional baseline B0 must precede any optimisation experiment." },
  { id: "DEC-09", status: "CONFIRMED", text: "Primary CPU stack: asf_search + burst2safe -> ISCE2 topsStack -> SNAPHU (tophu benchmarked fallback) -> MintPy." },
  { id: "DEC-10", status: "CONFIRMED", text: "SW Delhi NCR pilot (2021–2022, 61 epochs, Track 27 Asc, ref [28.61864, 77.03276] via DEC-19, Grade B/C)." },
  { id: "DEC-11", status: "CONFIRMED", text: "Single-track Line-of-Sight (LOS mm/yr) output; dual-track vertical deferred." },
  { id: "DEC-12", status: "CONFIRMED", text: "Quantitative quality gate locked from B0 sigma_stable = 3.8236 mm/yr (RMSE<=6.69, |bias|<=2.29, r>=0.90, F1>=0.85)." },
  { id: "DEC-15", status: "CONFIRMED", text: "B0 baseline locked as dense_sbas (48 d / 200 m / 9x3 looks / SNAPHU)." },
  { id: "DEC-17/18", status: "CONFIRMED", text: "Primary workstreams WS-A..WS-D & peer-reviewer pairings confirmed; DEC-18 M1 closure." },
  { id: "DEC-19", status: "CONFIRMED", text: "Delhi B0 ref point shifted 154.8 m NW to 230/230 SNAPHU-connected scatterer [28.61864, 77.03276]." },
  { id: "DEC-20", status: "CONFIRMED", text: "PH-08 execution & fresh ASF split_staging telemetry transferred to WS-B (Yash); WS-C owns evaluation." },
];

export function ProjectInfoView() {
  const [decFilter, setDecFilter] = useState<"ALL" | "CONFIRMED" | "PROPOSED">("ALL");
  const visibleDecisions = DECISIONS.filter((d) => decFilter === "ALL" || d.status === decFilter);

  return (
    <div className="max-w-5xl space-y-12">
      {/* Editorial Header */}
      <section className="space-y-3">
        <Eyebrow>EYICPS#50 · RESEARCH METHODOLOGY &amp; GOVERNANCE</Eyebrow>
        <h1 className="font-display text-2xl font-extrabold uppercase tracking-tight text-white sm:text-4xl">
          DHARA-DRISHTI ARCHITECTURE &amp; SCOPE
        </h1>
        <p className="max-w-3xl text-sm leading-relaxed text-[#9a9c93]">
          An India-specific computational cost and cross-city transferability study for urban
          land subsidence mapping. One shared codebase (
          <span className="font-mono text-[#e5e6df]">MOD-01</span> through{" "}
          <span className="font-mono text-[#e5e6df]">MOD-09</span>) runs both conventional
          baseline <span className="font-mono text-[#e5e6df]">B0</span> and parameter sweeps on
          commodity laptop CPUs.
        </p>
      </section>

      {/* Stack + Limitations */}
      <section className="grid grid-cols-1 gap-10 border-t border-white/[0.08] pt-10 lg:grid-cols-2">
        <div className="rounded-[24px] border border-white/[0.08] bg-[#191a17] p-6">
          <SectionHeader title="Processing Software Stack" />
          <dl className="mt-4 divide-y divide-white/[0.06] text-xs">
            <StackRow stage="SAR Ingestion" tool="asf_search · burst2safe" />
            <StackRow stage="Coregistration" tool="ISCE2 2.6.3 topsStack" />
            <StackRow stage="Phase Unwrapping" tool="SNAPHU 2.0.7 / tophu 0.2.1" />
            <StackRow stage="SBAS Inversion" tool="MintPy 1.6.4 · GDAL 3.10" />
          </dl>
        </div>

        <div className="space-y-4 py-2">
          <SectionHeader title="Known Scientific & Technical Limitations" />
          <ul className="space-y-4 text-xs leading-relaxed text-[#b7b9b2]">
            <li className="border-l-2 border-[#f5c527] pl-4">
              <strong className="font-semibold text-white">12-Day Single-Satellite Cadence:</strong>{" "}
              Sentinel-1 images Indian cities on a nominal 12-day cycle with periodic gaps,
              precluding near-real-time subsidence alerting.
            </li>
            <li className="border-l-2 border-[#f5c527] pl-4">
              <strong className="font-semibold text-white">Line-of-Sight (LOS) Geometry:</strong>{" "}
              Single ascending track maps 1D LOS projections rather than pure vertical displacement
              until validated dual-track decomposition exists.
            </li>
            <li className="border-l-2 border-[#f5c527] pl-4">
              <strong className="font-semibold text-white">
                Validation Grade C (No 2021–2022 GNSS):
              </strong>{" "}
              UNR <span className="font-mono text-white">DELH</span> has zero observations inside
              2021–2022; physical plausibility relies on <span className="font-mono">B0</span>,
              stable-area scatter, and published <span className="font-mono">B1</span> hotspots.
            </li>
          </ul>
        </div>
      </section>

      {/* Workstreams Table */}
      <section className="space-y-5 border-t border-white/[0.08] pt-10">
        <SectionHeader
          eyebrow="DEC-17 / UNR-06 Governance"
          title="Team Workstreams & Peer Reviewers"
          subtitle="Clear ownership boundaries across MOD-01 through MOD-09"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/[0.08] text-[11px] font-medium text-[#8e9088]">
              <tr>
                <th className="py-2.5 pr-4">Stream</th>
                <th className="py-2.5 pr-4">Owner</th>
                <th className="py-2.5 pr-4">Assigned Modules</th>
                <th className="py-2.5 pr-4">Primary Focus</th>
                <th className="py-2.5">Peer Reviewer</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05]">
              {WORKSTREAMS.map((w) => (
                <tr key={w.ws}>
                  <td className="py-3.5 pr-4 font-mono font-semibold text-[#f5c527]">{w.ws}</td>
                  <td className="py-3.5 pr-4 font-medium text-white">{w.owner}</td>
                  <td className="py-3.5 pr-4 font-mono text-[11px] text-[#e5e6df]">{w.modules}</td>
                  <td className="max-w-md py-3.5 pr-4 leading-relaxed text-[#9a9c93]">
                    {w.focus}
                  </td>
                  <td className="py-3.5 text-[#b7b9b2]">{w.reviewer}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Milestones & Decision Registry */}
      <section className="grid grid-cols-1 gap-10 border-t border-white/[0.08] pt-10 lg:grid-cols-2">
        <div>
          <SectionHeader title="Implementation Milestones (M1 – M10)" />
          <div className="mt-4 divide-y divide-white/[0.06]">
            {MILESTONES.map((m) => (
              <div key={m.id} className="flex items-start justify-between gap-4 py-3.5 text-xs">
                <div>
                  <div className="flex items-baseline gap-2">
                    <span className="font-mono text-[11px] text-[#f5c527]">{m.id}</span>
                    <span className="font-medium text-white">{m.name}</span>
                  </div>
                  <p className="mt-1 text-[11px] leading-relaxed text-[#9a9c93]">{m.note}</p>
                </div>
                <StatusIndicator status={m.status} className="shrink-0 pt-0.5" />
              </div>
            ))}
          </div>
        </div>

        <div>
          <SectionHeader
            title="Decision Log Summary"
            action={
              <div className="flex gap-1 rounded-full border border-white/[0.08] bg-[#191a17] p-1">
                {(["ALL", "CONFIRMED", "PROPOSED"] as const).map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setDecFilter(f)}
                    className={cn(
                      "rounded-full px-3 py-1 text-[11px] transition-colors",
                      decFilter === f
                        ? "bg-[#f5c527] font-semibold text-[#121311]"
                        : "text-[#9a9c93] hover:text-white"
                    )}
                  >
                    {f === "ALL" ? "All" : f === "CONFIRMED" ? "Confirmed" : "Proposed"}
                  </button>
                ))}
              </div>
            }
          />
          <div className="mt-4 max-h-[390px] divide-y divide-white/[0.06] overflow-y-auto pr-1">
            {visibleDecisions.map((d) => (
              <div key={d.id} className="py-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-semibold text-[#f5c527]">{d.id}</span>
                  <span className="font-mono text-[10px] text-[#8e9088]">{d.status}</span>
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#b7b9b2]">{d.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <SubtleNote>
        This frontend operates strictly as a static presentation layer inside{" "}
        <span className="font-mono text-white">frontend/</span>, preserving all scientific modules (
        <span className="font-mono text-white">src/dhara_drishti/*</span>) and active WSL2{" "}
        <span className="font-mono text-white">PH-07</span> processing untouched.
      </SubtleNote>
    </div>
  );
}

function StackRow({ stage, tool }: { stage: string; tool: string }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3">
      <dt className="text-[#8e9088]">{stage}</dt>
      <dd className="font-mono text-[#f6f6f2]">{tool}</dd>
    </div>
  );
}
