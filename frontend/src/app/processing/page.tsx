"use client";

import { useMemo, useState } from "react";
import { Cpu, Lock, Play, RefreshCw, ShieldCheck, Square } from "lucide-react";
import { dharaClient } from "@/lib/data/client";
import { formatDuration } from "@/lib/utils";
import { useReadingMode } from "@/lib/mode-context";
import { usePublishPageContext } from "@/lib/chat/chat-context";
import { SectionHeader } from "@/components/ui/badge";
import {
  Button,
  Empty,
  Field,
  Notice,
  ScrollTable,
  Select,
} from "@/components/ui/controls";
import { CaveatBlock } from "@/components/ui/caveat-block";

interface LiveJobRecord {
  job_id: string;
  city_id: string;
  experiment_id: string;
  config_hash: string;
  status: string;
  created_utc: string;
  finished_utc?: string | null;
  dry_run?: boolean;
  telemetry?: {
    stages_completed?: string[];
    last_stage?: string | null;
    elapsed_wall_sec?: number;
    cpu_sec?: number | null;
    peak_rss_gb?: number | null;
    peak_disk_gb?: number | null;
    cache_state?: string | null;
    failed_stage?: string | null;
    error_message?: string | null;
  };
}

interface PreflightState {
  ready: boolean;
  city_id: string;
  experiment_id: string;
  config_hash: string;
  city_config: string;
  experiment_config: string;
  input_manifest_present: boolean;
  cpu_logical: number | null;
  cpu_physical: number | null;
  ram_total_gb: number;
  ram_available_gb: number;
  disk_free_gb: number;
  warnings: string[];
  errors: string[];
}

export default function ProcessingPage() {
  const { isAdvanced } = useReadingMode();
  const { ph04 } = useMemo(() => dharaClient.getOverview(), []);
  const liveApiEnabled = dharaClient.hasLiveApi();

  const [cityId, setCityId] = useState("delhi_ncr");
  const [experimentId, setExperimentId] = useState("baseline_b0");
  const [maxTemporalDays, setMaxTemporalDays] = useState("48");
  const [forceCold, setForceCold] = useState(false);
  const [dryRun, setDryRun] = useState(true);
  const [runnerToken, setRunnerToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [preflight, setPreflight] = useState<PreflightState | null>(null);
  const [jobs, setJobs] = useState<LiveJobRecord[]>([]);

  usePublishPageContext("/processing", {
    pageTitle: "Processing Centre",
    summary: `CPU-first MOD-07 run preflight and telemetry planner (city: ${cityId}, config: ${experimentId}, liveApi: ${liveApiEnabled ? "configured" : "static"}).`,
    activeCityId: cityId,
  });

  const cityYaml = `configs/cities/${cityId}.yaml`;
  const expYaml = `configs/experiments/${experimentId}.yaml`;
  const cliCommand = [
    "python scripts/run_pipeline.py",
    cityYaml,
    expYaml,
    forceCold ? "--force-cold-cache" : null,
    maxTemporalDays !== "48"
      ? `--set max_temporal_days=${maxTemporalDays}`
      : null,
  ]
    .filter(Boolean)
    .join(" ");

  async function handlePreflight() {
    if (!liveApiEnabled) return;
    setBusy(true);
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const res = await dharaClient.preflightJob(runnerToken, {
        city_id: cityId,
        experiment_id: experimentId,
        overrides: { max_temporal_days: Number(maxTemporalDays) },
      });
      setPreflight(res);
      setStatusMessage(
        res?.ready
          ? `Pre-flight passed (${res.config_hash.slice(0, 12)})`
          : "Pre-flight recorded missing prerequisites.",
      );
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Preflight failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit() {
    if (!liveApiEnabled) return;
    setBusy(true);
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const idempotencyKey = `${cityId}-${experimentId}-${maxTemporalDays}-${dryRun ? "dry" : "run"}-${Math.floor(Date.now() / 5000)}`;
      const created = (await dharaClient.submitJob(runnerToken, {
        city_id: cityId,
        experiment_id: experimentId,
        overrides: { max_temporal_days: Number(maxTemporalDays) },
        idempotency_key: idempotencyKey,
        force_cold_cache: forceCold,
        dry_run: dryRun,
      })) as LiveJobRecord | null;
      if (created) {
        setJobs((prev) => [
          created,
          ...prev.filter((j) => j.job_id !== created.job_id),
        ]);
        setStatusMessage(`Submitted ${created.job_id} (${created.status}).`);
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Submit failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRefreshJobs() {
    if (!liveApiEnabled) return;
    setBusy(true);
    setErrorMessage(null);
    try {
      const res = await dharaClient.listJobs(runnerToken);
      if (res) setJobs(res.jobs);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Refresh failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCancel(jobId: string) {
    if (!liveApiEnabled) return;
    setBusy(true);
    setErrorMessage(null);
    try {
      const updated = (await dharaClient.cancelJob(
        runnerToken,
        jobId,
      )) as LiveJobRecord | null;
      if (updated) {
        setJobs((prev) => prev.map((j) => (j.job_id === jobId ? updated : j)));
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Cancel failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleResume(jobId: string) {
    if (!liveApiEnabled) return;
    setBusy(true);
    setErrorMessage(null);
    try {
      const resumed = (await dharaClient.resumeJob(
        runnerToken,
        jobId,
      )) as LiveJobRecord | null;
      if (resumed) {
        setJobs((prev) => [resumed, ...prev]);
        setStatusMessage(`Resumed ${jobId} -> ${resumed.job_id}`);
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Resume refused.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-8">
      <SectionHeader
        eyebrow="MOD-07 CPU Workspace"
        title="CPU Processing Centre"
        subtitle={
          isAdvanced
            ? "Single shared MOD-01/MOD-07 orchestrator contract for reproducible B0 and D3 CPU execution, hardware preflight, and stage resource accounting."
            : "Inspect verified laptop CPU compute costs and prepare reproducible Sentinel-1 runs. Public browsing stays strictly read-only."
        }
      />

      <div className="rounded-xl border border-ink/[0.12] bg-panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-medium text-ink">
            <Lock className="h-4 w-4 text-accent" />
            <span>
              Permission boundary: Public visitors are read-only; live job
              execution requires an authorised runner token.
            </span>
          </div>
          <span className="rounded-md border border-ink/[0.12] bg-canvas px-2.5 py-1 font-mono text-xs text-soft">
            {liveApiEnabled
              ? "Live FastAPI endpoint configured"
              : "Static archive mode (Vercel / offline)"}
          </span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="space-y-1.5 text-xs text-soft">
            <span>City configuration</span>
            <Select
              label="City configuration"
              value={cityId}
              onChange={(e) => setCityId(e.target.value)}
            >
              <option value="delhi_ncr">delhi_ncr (61 epochs verified)</option>
              <option value="ahmedabad">ahmedabad (3-epoch screened)</option>
            </Select>
          </label>

          <label className="space-y-1.5 text-xs text-soft">
            <span>Experiment configuration</span>
            <Select
              label="Experiment configuration"
              value={experimentId}
              onChange={(e) => setExperimentId(e.target.value)}
            >
              <option value="baseline_b0">
                baseline_b0 (dense SBAS + SNAPHU)
              </option>
              <option value="d3_009_tophu_icu">
                d3_009_tophu_icu (tophu ICU, known FAIL)
              </option>
            </Select>
          </label>

          <label className="space-y-1.5 text-xs text-soft">
            <span>Max temporal baseline (days)</span>
            <Select
              label="Max temporal baseline days"
              value={maxTemporalDays}
              onChange={(e) => setMaxTemporalDays(e.target.value)}
            >
              <option value="48">48 days (B0 default)</option>
              <option value="36">36 days</option>
              <option value="24">24 days</option>
            </Select>
          </label>

          <div className="flex flex-col justify-end gap-2 text-xs text-ink">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={forceCold}
                onChange={(e) => setForceCold(e.target.checked)}
              />
              <span>Force cold cache (re-run coregistration)</span>
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={dryRun}
                onChange={(e) => setDryRun(e.target.checked)}
              />
              <span>Pre-flight dry run only</span>
            </label>
          </div>
        </div>

        <div className="rounded-lg border border-ink/[0.1] bg-canvas p-3 space-y-1.5">
          <div className="text-[11px] font-medium uppercase tracking-wider text-muted">
            Reproducible MOD-07 CLI invocation (Linux / WSL2 CPU stack)
          </div>
          <pre className="overflow-x-auto font-mono text-xs text-accent">
            {cliCommand}
          </pre>
        </div>

        {liveApiEnabled ? (
          <div className="space-y-3 border-t border-ink/[0.08] pt-4">
            <div className="flex flex-wrap items-center gap-2">
              <Field
                label="Authorised runner Bearer token"
                type="password"
                placeholder="Enter DHARA_RUNNER_TOKEN (session memory only)"
                value={runnerToken}
                onChange={(e) => setRunnerToken(e.target.value)}
              />
              <Button disabled={busy} onClick={() => void handlePreflight()}>
                <ShieldCheck size={15} />
                Preflight check
              </Button>
              <Button
                className="primary"
                disabled={busy}
                onClick={() => void handleSubmit()}
              >
                <Play size={15} />
                {dryRun ? "Submit dry run" : "Submit CPU job"}
              </Button>
              <Button disabled={busy} onClick={() => void handleRefreshJobs()}>
                <RefreshCw size={15} />
                Refresh jobs
              </Button>
            </div>
            {statusMessage && <Notice>{statusMessage}</Notice>}
            {errorMessage && (
              <p role="alert" className="text-sm text-danger">
                {errorMessage}
              </p>
            )}
            {preflight && (
              <div className="rounded-lg border border-ink/[0.1] bg-canvas p-3 text-xs text-soft space-y-1">
                <div>
                  Config hash:{" "}
                  <code className="text-ink">{preflight.config_hash}</code> ·
                  CPU threads: {preflight.cpu_logical ?? "—"} · RAM free:{" "}
                  {preflight.ram_available_gb} / {preflight.ram_total_gb} GB ·
                  Disk free: {preflight.disk_free_gb} GB
                </div>
                {preflight.errors.length > 0 && (
                  <div className="text-danger">
                    Errors: {preflight.errors.join("; ")}
                  </div>
                )}
                {preflight.warnings.length > 0 && (
                  <div className="text-amber">
                    Notes: {preflight.warnings.join("; ")}
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <Empty>
            Remote execution is disabled on static deployments
            (`NEXT_PUBLIC_DHARA_API_URL` unset). Set `DHARA_RUNNER_TOKEN` and
            start `scripts/run_api_server.py` locally or on your CPU workstation
            to run authenticated preflight, submission, cancellation, and
            resumption.
          </Empty>
        )}
      </div>

      {jobs.length > 0 && (
        <div className="rounded-xl border border-ink/[0.12] bg-panel p-5 space-y-3">
          <h2 className="text-base font-semibold text-ink">
            Active &amp; Recent Processing Jobs
          </h2>
          <ScrollTable label="Processing jobs">
            <thead>
              <tr className="border-b border-ink/[0.1] text-muted">
                <th className="py-2 pr-3">Job ID</th>
                <th className="py-2 pr-3">City / Experiment</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Stages</th>
                <th className="py-2 pr-3">Wall / RSS</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.job_id} className="border-b border-ink/[0.06]">
                  <td className="py-2 pr-3 font-mono text-ink">{job.job_id}</td>
                  <td className="py-2 pr-3 text-soft">
                    {job.city_id} · {job.experiment_id}
                  </td>
                  <td className="py-2 pr-3 font-mono">{job.status}</td>
                  <td className="py-2 pr-3 text-soft">
                    {job.telemetry?.last_stage ?? "preflight"}
                  </td>
                  <td className="py-2 pr-3 font-mono text-soft">
                    {job.telemetry?.elapsed_wall_sec ?? 0} s ·{" "}
                    {job.telemetry?.peak_rss_gb ?? "—"} GB
                  </td>
                  <td className="py-2">
                    <div className="flex gap-1.5">
                      {job.status === "RUNNING" && (
                        <Button onClick={() => void handleCancel(job.job_id)}>
                          <Square size={13} />
                          Cancel
                        </Button>
                      )}
                      {(job.status === "FAILED" ||
                        job.status === "CANCELLED") && (
                        <Button onClick={() => void handleResume(job.job_id)}>
                          <RefreshCw size={13} />
                          Resume
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </ScrollTable>
        </div>
      )}

      <div className="rounded-xl border border-ink/[0.12] bg-panel p-5 space-y-3">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-accent" />
          <h2 className="text-base font-semibold text-ink">
            Reference Telemetry: Delhi NCR 61-Epoch Baseline (B0 Cold Stack)
          </h2>
        </div>
        <p className="text-xs text-soft">
          Measured on local WSL2 CPU without GPU (`7.69 h` cold compute, `4.64
          GB` peak RSS, `86.88 GB` peak scratch). Download wall time is profiled
          separately from local CPU compute.
        </p>
        <ScrollTable label="Reference B0 stage telemetry">
          <thead>
            <tr className="border-b border-ink/[0.1] text-muted">
              <th className="py-2 pr-3">Module</th>
              <th className="py-2 pr-3">Stage</th>
              <th className="py-2 pr-3">Wall Time</th>
              <th className="py-2 pr-3">CPU Time</th>
              <th className="py-2 pr-3">Peak RAM</th>
              <th className="py-2 pr-3">Peak Scratch</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {ph04.stageMetrics.map((row, idx) => (
              <tr
                key={`${row.moduleId}-${row.stageName}-${idx}`}
                className="border-b border-ink/[0.06]"
              >
                <td className="py-2 pr-3 font-mono text-accent">
                  {row.moduleId}
                </td>
                <td className="py-2 pr-3 text-ink">{row.stageName}</td>
                <td className="py-2 pr-3 font-mono">
                  {formatDuration(row.wallSec)}
                </td>
                <td className="py-2 pr-3 font-mono text-soft">
                  {row.cpuSec !== null
                    ? formatDuration(row.cpuSec)
                    : "Unavailable"}
                </td>
                <td className="py-2 pr-3 font-mono text-soft">
                  {row.peakRssGb.toFixed(2)} GB
                </td>
                <td className="py-2 pr-3 font-mono text-soft">
                  {row.peakDiskGb.toFixed(2)} GB
                </td>
                <td className="py-2 font-mono text-accent">{row.status}</td>
              </tr>
            ))}
          </tbody>
        </ScrollTable>
      </div>

      <CaveatBlock />
    </div>
  );
}
