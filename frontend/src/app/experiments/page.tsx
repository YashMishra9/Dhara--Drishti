"use client";

import rasterMetadata from "@/data/verified/delhi_b0_raster_meta.json";
import { useMemo, useState } from "react";
import {
  Button,
  Dialog,
  Field,
  Select,
  ScrollTable,
  Notice,
  Empty,
} from "@/components/ui/controls";
import scaling from "@/data/verified/ph07_scaling_snapshot.json";
import { Lock, Download } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import type { ExperimentRunSummary } from "@/lib/data/types";
import { formatDuration } from "@/lib/utils";
import { Eyebrow, SectionHeader } from "@/components/ui/badge";
import { useReadingMode } from "@/lib/mode-context";
import { CaveatBlock } from "@/components/ui/caveat-block";
import { ExperimentCharts } from "@/components/experiments/experiment-charts";
import { usePublishPageContext } from "@/lib/chat/chat-context";

const GATE_THRESHOLDS = [
  {
    metric: "Minimum area kept",
    codeKey: "min_coverage_pct",
    value: "85.0%",
    note: "Must retain at least 85% of the reliable ground pixels mapped by the baseline run",
  },
  {
    metric: "Max speed error vs. baseline",
    codeKey: "max_rmse_mmyr",
    value: "6.6912 mm/yr",
    note: "Root-mean-square speed difference cannot exceed 1.75× quiet-zone background noise (3.8236 mm/yr)",
  },
  {
    metric: "Max overall bias shift",
    codeKey: "max_abs_bias_mmyr",
    value: "2.2941 mm/yr",
    note: "Average systematic shift across the city must stay within 0.60× background noise",
  },
  {
    metric: "Map pattern match score",
    codeKey: "min_spatial_r",
    value: "0.90",
    note: "Pearson correlation across 500 m blocks must closely mirror the full baseline map",
  },
  {
    metric: "Sinking hotspot accuracy",
    codeKey: "min_hotspot_f1",
    value: "0.85",
    note: "F1 overlap on fast-sinking patches (>= 11.4707 mm/yr = 3× quiet noise)",
  },
  {
    metric: "Max quiet-area noise",
    codeKey: "max_stable_std_mmyr",
    value: "5.7353 mm/yr",
    note: "Spread across stable non-sinking urban ground cannot exceed 1.50× baseline noise",
  },
  {
    metric: "Match prior published hotspot",
    codeKey: "require_b1_non_fail",
    value: "true",
    note: "Must agree in direction and scale with Garg et al. (2022) sinking zones",
  },
];

const SCOPE_FILTERS = [
  { id: "ALL", label: "All Runs" },
  { id: "PH-02 Validation", label: "Early Checks (2–3 Dates)" },
  { id: "PH-04 Completed Baseline", label: "61-Date Baseline" },
  { id: "PH-07 D3 Sweep", label: "Speed Tests" },
  { id: "PH-07 Scaling Curve", label: "Data Size Scaling" },
] as const;

export default function ExperimentsPage() {
  const { isAdvanced } = useReadingMode();
  const { runs, benchmarks, ph04 } = dharaClient.getExperiments();
  const [scopeFilter, setScopeFilter] = useState<string>("ALL");

  const [query, search] = useState("");
  const [sort, order] = useState("default");
  const [inspected, inspect] = useState<ExperimentRunSummary | null>(null);
  const [exported, setExported] = useState(false);
  const cold = scaling.points.find((row) => row.label === "B0-N61-cold")!;
  const visibleRuns = useMemo(() => {
    const filtered = runs.filter(
      (r) =>
        (scopeFilter === "ALL" || scopeFilter === r.scope) &&
        [r.name, r.id, r.unwrapper, r.gateVerdict, r.qualityNote]
          .join(" ")
          .toLowerCase()
          .includes(query.trim().toLowerCase()),
    );
    if (sort === "default") return filtered;
    return filtered.sort((a, b) => {
      if (sort === "name") return a.name.localeCompare(b.name);
      const key = sort === "memory" ? "peakRssGb" : "totalComputeWallSec";
      const x = a[key],
        y = b[key];
      return x == null
        ? Number(y != null)
        : y == null
          ? -1
          : sort === "longest"
            ? y - x
            : x - y;
    });
  }, [query, runs, sort, scopeFilter]);
  function exportRecords() {
    const url = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            {
              study: "Delhi NCR",
              city_id: rasterMetadata.city_id,
              period: [rasterMetadata.epoch_start, rasterMetadata.epoch_end],
              qualityReference: "B0 relative LOS (mm/yr), not ground truth",
              source: "/api/v1/experiments.json",
              baseline: cold,
              results: visibleRuns,
            },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      ),
    );
    const link = document.createElement("a");
    link.download = "dhara-experiments.json";
    link.href = url;
    link.click();
    setExported(true);
    setTimeout(() => {
      URL.revokeObjectURL(url);
      setExported(false);
    }, 2400);
  }
  usePublishPageContext("/experiments", {
    pageTitle: "Experiments & Resource Usage",
    summary: `Comparing B0 baseline, failed D3-001..009 quality-gate runs, and 4-point stack scaling (filter: ${scopeFilter}, ${visibleRuns.length} runs shown).`,
    experimentScope: scopeFilter,
  });

  return (
    <div className="space-y-10">
      <section className="space-y-5">
        <div className="max-w-3xl space-y-2">
          <Eyebrow>Delhi NCR · Benchmark archive</Eyebrow>
          <h1>Experiments and resource use</h1>
          <p className="text-sm text-muted">
            All nine D3 candidates missed the locked quality gate. B0 remains
            the reference. Compare runs within the same processing scope and
            cache state.
          </p>
        </div>
        <div className="surface p-5">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <h2 className="font-semibold text-lg">
              B0 · 61 observations, 230 pairs
            </h2>
            <span className="text-accent text-xs font-medium">
              Grade B · Cold cache
            </span>
          </div>
          <dl className="grid grid-cols-2 md:grid-cols-4 gap-5 my-5">
            {[
              ["Wall time", (cold.compute_wall_sec / 3600).toFixed(2) + " h"],
              ["Sampled CPU", (cold.compute_cpu_sec / 3600).toFixed(3) + " h"],
              ["Peak RAM", cold.peak_rss_gb.toFixed(2) + " GB"],
              ["Peak scratch", cold.peak_scratch_gb.toFixed(2) + " GB"],
            ].map(([key, v]) => (
              <div key={key}>
                <dt className="text-xs text-muted">{key}</dt>
                <dd className="text-2xl font-medium mt-1 tracking-tight">
                  {v}
                </dd>
              </div>
            ))}
          </dl>
          <div className="flex items-center text-xs justify-between">
            <strong>Filtering and phase unwrapping</strong>
            <span>47.58% of wall time</span>
          </div>
          <div className="h-2 rounded bg-raised mt-2 mb-3">
            <div className="h-full w-[47.58%] bg-amber rounded" />
          </div>
          <p className="text-xs text-muted">
            Processing excludes downloads. CPU samples are incomplete. Missing
            stage CPU times are unavailable. Retained output{" "}
            {cold.retained_output_gb.toFixed(2)} GB. The 30.3× speedup applied
            to one pair only.
          </p>
        </div>
      </section>
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-semibold">
            Run archive{" "}
            <span className="text-muted text-sm">({visibleRuns.length})</span>
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <Field
              type="search"
              label="Search experiments"
              value={query}
              onChange={(e) => search(e.target.value)}
              placeholder="Search runs or verdicts"
            />
            <Select
              label="Experiment scope"
              value={scopeFilter}
              onChange={(e) => setScopeFilter(e.target.value)}
            >
              {SCOPE_FILTERS.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.label}
                </option>
              ))}
            </Select>
            <Select
              label="Sort experiments"
              value={sort}
              onChange={(e) => order(e.target.value)}
            >
              <option value="default">Run order</option>
              <option value="name">Name</option>
              <option value="time">Shortest first</option>
              <option value="longest">Longest first</option>
              <option value="memory">Lowest RAM</option>
            </Select>
            <Button onClick={exportRecords} disabled={!visibleRuns.length}>
              <Download />
              Export JSON
            </Button>
          </div>
        </div>
        {exported && <Notice>Prepared filtered run archive</Notice>}
        <p className="text-xs text-muted">
          Open a run for settings and gate evidence. A dash means the metric is
          unavailable. F1 measures hotspot agreement with B0.
        </p>
        {visibleRuns.length === 0 ? (
          <Empty>
            No runs match these filters.{" "}
            <button
              className="text-accent"
              onClick={() => {
                search("");
                setScopeFilter("ALL");
              }}
            >
              Reset filters
            </button>
          </Empty>
        ) : (
          <div className="surface overflow-hidden">
            <ScrollTable label="Filtered experiment results">
              <thead>
                <tr>
                  {[
                    "Experiment",
                    "Gate",
                    "Cache",
                    "Wall time",
                    "Peak RAM",
                    "RMSE (mm/yr)",
                    "F1",
                  ].map((key) => (
                    <th key={key}>{key}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visibleRuns.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <button
                        className="text-accent text-left hover:underline font-medium"
                        onClick={() => inspect(r)}
                      >
                        {r.name}
                      </button>
                      <div className="text-muted mt-1">{r.scope}</div>
                    </td>
                    <td>
                      <span
                        className={
                          r.gateVerdict === "FAIL"
                            ? "text-danger"
                            : r.gateVerdict === "BASELINE" ||
                                r.gateVerdict === "PASS"
                              ? "text-accent"
                              : "text-muted"
                        }
                      >
                        {r.gateVerdict ?? "Ungated"}
                      </span>
                    </td>
                    <td>{r.cacheState}</td>
                    <td>
                      {r.totalComputeWallSec == null
                        ? "—"
                        : formatDuration(r.totalComputeWallSec)}
                    </td>
                    <td>
                      {r.peakRssGb == null
                        ? "—"
                        : r.peakRssGb.toFixed(2) + " GB"}
                    </td>
                    <td>{r.rmseMmYr?.toFixed(3) ?? "—"}</td>
                    <td>{r.hotspotF1?.toFixed(3) ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </ScrollTable>
          </div>
        )}
        {inspected && (
          <Dialog title="Experiment details" close={() => inspect(null)}>
            <h3 className="text-lg font-semibold">{inspected.name}</h3>
            <p className="text-soft my-4 text-sm">{inspected.qualityNote}</p>
            <dl className="divide-y divide-ink/10">
              {Object.entries(inspected)
                .filter(([key]) => !["name", "qualityNote"].includes(key))
                .map(([key, value]) => (
                  <div
                    className="flex justify-between py-2 gap-3 text-xs"
                    key={key}
                  >
                    <dt className="text-muted capitalize">
                      {key.replace(/[A-Z]/g, (c) => " " + c.toLowerCase())}
                    </dt>
                    <dd className="text-right">{value ?? "Unavailable"}</dd>
                  </div>
                ))}
            </dl>
          </Dialog>
        )}
      </section>
      <ExperimentCharts
        ph04={ph04}
        realPair={benchmarks.realPair}
        syntheticScaling={benchmarks.syntheticScaling}
      />

      {/* Quality Gate Registry (Detailed thresholds in Advanced Mode) */}
      {isAdvanced && (
        <section className="space-y-4 border-t border-ink/[0.08] pt-10">
          <SectionHeader
            eyebrow="PRE-REGISTERED PASS / FAIL RULES (DEC-12)"
            title="Minimum Quality Standards"
            subtitle="Faster settings must pass every rule below—calibrated from the Delhi baseline's quiet-zone noise (3.8236 mm/yr)—to qualify as a reliable shortcut."
            action={
              <span className="inline-flex items-center gap-1.5 rounded-full bg-raised px-3.5 py-1.5 font-mono text-[11px] text-accent">
                <Lock className="h-3.5 w-3.5" />
                LOCKED STANDARDS
              </span>
            }
          />

          {isAdvanced && (
            <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px]">
              <span className="text-muted">Reproducible configs:</span>
              <a
                href="/downloads/configs/baseline_b0.yaml"
                download
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-ink hover:border-accent hover:text-accent"
              >
                baseline_b0.yaml
              </a>
              <a
                href="/downloads/configs/delhi_ncr_d3.yaml"
                download
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-ink hover:border-accent hover:text-accent"
              >
                delhi_ncr_d3.yaml
              </a>
              <a
                href="/downloads/configs/quality_gate.yaml"
                download
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-ink hover:border-accent hover:text-accent"
              >
                quality_gate.yaml
              </a>
              <a
                href="/api/v1/experiments.json"
                target="_blank"
                rel="noreferrer"
                className="rounded-full border border-ink/[0.12] bg-panel px-3 py-1 font-mono text-accent hover:border-accent"
              >
                /api/v1/experiments.json
              </a>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-ink/[0.08] text-[11px] font-medium text-muted">
                <tr>
                  <th className="py-2.5 pr-4">Quality Indicator</th>
                  <th className="py-2.5 pr-4">Required Limit</th>
                  <th className="py-2.5">What It Checks</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink/[0.05]">
                {GATE_THRESHOLDS.map((t) => (
                  <tr key={t.codeKey}>
                    <td className="py-3 pr-4">
                      <div className="font-medium text-ink">{t.metric}</div>
                      <div className="font-mono text-[11px] text-muted">
                        {t.codeKey}
                      </div>
                    </td>
                    <td className="py-3 pr-4 font-mono text-[11px] text-accent">
                      {t.value}
                    </td>
                    <td className="py-3 text-muted">{t.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <CaveatBlock />
    </div>
  );
}
