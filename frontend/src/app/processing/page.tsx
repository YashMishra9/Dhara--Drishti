"use client";

import { useEffect, useMemo, useState } from "react";
import { Cpu, Lock, Play, RefreshCw, ShieldCheck, Square } from "lucide-react";
import { additions, delhiRelease } from "@/lib/data/releases";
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
  failure?: string;
  successor?: string;
  resumed_from_job_id?: string;
  resume_stage?: string;
  input_sha256?: string;
  result?: {
    run_id: string;
    valid_pixels: number;
    artifacts: Record<string, { sha256: string }>;
  };
  telemetry?: {
    stages_completed?: string[];
    events?: { stage: string; event: string }[];
    worker_elapsed_sec?: number;
    worker_rss_bytes?: number;
    worker_cpu_sec?: number;
    workspace_bytes?: number;
    last_stage_status?: string;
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
  input_sha256?: string;
  limits?: {
    cpu_threads: number;
    worker_rss_bytes: number;
    workspace_bytes: number;
    timeout_sec: number;
  };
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

  const [manifest, setManifest] = useState("");
  const active = jobs.some((j) =>
    ["RUNNING", "CANCEL_REQUESTED", "QUEUED"].includes(j.status),
  );
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    if (!active || !runnerToken || busy) return;
    let closed = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const result = await dharaClient.listJobs(runnerToken);
        if (!closed && result) {
          setOffline(false);
          setJobs(result.jobs);
        }
      } catch {
        if (!closed) setOffline(true);
      }
      if (!closed) timer = setTimeout(poll, 1500);
    }
    timer = setTimeout(poll, 400);
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [active, runnerToken, busy]);
  function invalidate() {
    setStatusMessage(null);
    setErrorMessage(null);
    setPreflight(null);
  }
  async function download(job: LiveJobRecord, arrays = false) {
    try {
      const data = arrays
        ? await dharaClient.jobArrays(runnerToken, job.job_id)
        : new Blob([JSON.stringify(job, null, 2)], {
            type: "application/json",
          });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(data);
      a.download = job.job_id + (arrays ? "-los.npz" : "-receipt.json");
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Output unavailable.",
      );
    }
  }

  const cityYaml = `configs/cities/${cityId}.yaml`;
  const expYaml = `configs/experiments/${experimentId}.yaml`;
  const cliCommand = [
    "python scripts/run_pipeline.py",
    cityYaml,
    expYaml,
    // The baseline YAML defaults to the Delhi acquisition proposal.
    additions[cityId]
      ? "--input-manifest tmp/processing-inputs/" + cityId + "/staged.json"
      : null,
    forceCold ? "--force-cold-cache" : null,
    maxTemporalDays !== "48"
      ? `--set max_temporal_days=${maxTemporalDays}`
      : null,
  ]
    .filter(Boolean)
    .join(" ");

  async function handlePreflight() {
    setPreflight(null);
    if (!liveApiEnabled) return;
    setBusy(true);
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const res = await dharaClient.preflightJob(runnerToken, {
        city_id: cityId,
        experiment_id: experimentId,
        input_manifest: manifest || undefined,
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
      const idempotencyKey = crypto.randomUUID();
      const created = (await dharaClient.submitJob(runnerToken, {
        city_id: cityId,
        experiment_id: experimentId,
        input_manifest: manifest || undefined,
        overrides: { max_temporal_days: Number(maxTemporalDays) },
        idempotency_key: idempotencyKey,
        expected_config_hash: dryRun ? undefined : preflight?.config_hash,
        expected_input_sha256: dryRun ? undefined : preflight?.input_sha256,
        force_cold_cache: forceCold,
        dry_run: dryRun,
      })) as LiveJobRecord | null;
      if (created) {
        setJobs((prev) => [
          created,
          ...prev.filter((j) => j.job_id !== created.job_id),
        ]);
        setStatusMessage(`Submitted ${created.job_id}.`);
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
      if (res) {
        setOffline(false);
        setJobs(res.jobs);
        setStatusMessage(res.count + " jobs in this registry.");
      }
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
        setJobs((prev) => [
          resumed,
          ...prev.map((j) =>
            j.job_id === jobId ? { ...j, successor: resumed.job_id } : j,
          ),
        ]);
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
              disabled={busy}
              onChange={(e) => {
                invalidate();
                setManifest("");
                setForceCold(false);
                setCityId(e.target.value);
                const fixture = e.target.value === "synthetic";
                setExperimentId(fixture ? "cpu_fixture" : "baseline_b0");
                setMaxTemporalDays(fixture ? "72" : "48");
              }}
            >
              <option value="synthetic">
                Synthetic bowl · offline CPU test
              </option>
              {[delhiRelease, ...Object.values(additions)].map(({ meta }) => (
                <option key={meta.city_id} value={meta.city_id}>
                  {meta.city_id} ({meta.epoch_count} published B0 dates)
                </option>
              ))}
            </Select>
          </label>

          <label className="space-y-1.5 text-xs text-soft">
            <span>Experiment configuration</span>
            <Select
              label="Experiment configuration"
              value={experimentId}
              disabled={busy || cityId === "synthetic"}
              onChange={(e) => {
                invalidate();
                setExperimentId(e.target.value);
              }}
            >
              {cityId === "synthetic" && (
                <option value="cpu_fixture">CPU fixture · synthetic</option>
              )}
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
              disabled={busy}
              onChange={(e) => {
                invalidate();
                setMaxTemporalDays(e.target.value);
              }}
            >
              {cityId === "synthetic" && <option value="72">72 days</option>}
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
                disabled={busy}
                onChange={(e) => {
                  invalidate();
                  setForceCold(e.target.checked);
                }}
              />
              <span>Force cold cache (re-run coregistration)</span>
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                disabled={busy}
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
          {additions[cityId] && (
            <p>
              Supply a verified staged manifest for this city. Published maps
              and crop receipts are not processing inputs.
            </p>
          )}
          <pre className="overflow-x-auto font-mono text-xs text-accent">
            {manifest
              ? "Custom manifest selected. Use authenticated submission."
              : cliCommand}
          </pre>
        </div>

        {liveApiEnabled ? (
          <div className="space-y-3 border-t border-ink/[0.08] pt-4">
            <p className="text-xs text-soft">
              Only verified offline inputs can run. No acquisition. A dry run
              records validation only. To test the synthetic bowl, prepare the
              host with <code>python scripts/prepare_cpu_fixture.py</code>.
            </p>
            <Field
              label="Offline manifest path"
              placeholder="Optional · tmp/processing-inputs/.../inputs.json"
              value={manifest}
              disabled={busy}
              onChange={(e) => {
                invalidate();
                setManifest(e.target.value);
              }}
            />
            <div className="flex flex-wrap items-center gap-2">
              <Field
                label="Authorised runner Bearer token"
                type="password"
                placeholder="Enter DHARA_RUNNER_TOKEN (session memory only)"
                value={runnerToken}
                disabled={busy}
                autoComplete="off"
                onChange={(e) => {
                  invalidate();
                  setJobs([]);
                  setOffline(false);
                  setRunnerToken(e.target.value);
                }}
              />
              <Button
                disabled={busy || !runnerToken.trim()}
                onClick={() => void handlePreflight()}
              >
                <ShieldCheck size={15} />
                Preflight check
              </Button>
              <Button
                className="primary"
                disabled={
                  busy ||
                  !runnerToken.trim() ||
                  (!dryRun && (!preflight?.ready || active))
                }
                onClick={() => void handleSubmit()}
              >
                <Play size={15} />
                {dryRun ? "Submit dry run" : "Submit CPU job"}
              </Button>
              <Button
                disabled={busy || !runnerToken.trim()}
                onClick={() => void handleRefreshJobs()}
              >
                <RefreshCw size={15} />
                Refresh jobs
              </Button>
            </div>
            {statusMessage && (
              <div role="status" className="break-all">
                <Notice>{statusMessage}</Notice>
              </div>
            )}
            {errorMessage && (
              <p role="alert" className="text-sm text-danger">
                {errorMessage}
              </p>
            )}
            {preflight && (
              <div className="rounded-lg border border-ink/[0.1] bg-canvas p-3 text-xs text-soft space-y-1">
                <div>
                  Config hash:{" "}
                  <code className="text-ink break-all">
                    {preflight.config_hash}
                  </code>{" "}
                  · CPU threads: {preflight.cpu_logical ?? "—"} · RAM free:{" "}
                  {preflight.ram_available_gb} / {preflight.ram_total_gb} GB ·
                  Disk free: {preflight.disk_free_gb} GB
                </div>
                <div className="break-all">
                  Input SHA-256 {preflight.input_sha256 ?? "unverified"}{" "}
                </div>
                {preflight.limits && (
                  <div>
                    Limit {preflight.limits.cpu_threads} compute thread ·{" "}
                    {preflight.limits.worker_rss_bytes / 2 ** 20} MiB RAM ·{" "}
                    {preflight.limits.workspace_bytes / 2 ** 20} MiB workspace ·{" "}
                    {preflight.limits.timeout_sec} s
                  </div>
                )}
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

          {offline && (
            <p role="alert">
              Connection lost. Showing the last known status while reconnecting.
            </p>
          )}
          {jobs.map((job) => {
            const t = job.telemetry;
            const running = job.status === "RUNNING";
            const secs = (n?: number | null) =>
              n == null ? "—" : n.toFixed(3) + " s";
            const mb = (n?: number | null) =>
              n == null ? "—" : (n / 1e6).toFixed(3) + " MB";
            return (
              <article
                key={job.job_id}
                aria-label={job.job_id}
                className="space-y-2 border-t border-ink/10 py-3 text-sm break-words"
              >
                <div className="flex flex-wrap gap-2">
                  <strong
                    aria-live="polite"
                    className={
                      job.status === "FAILED" ? "text-danger" : "text-ink"
                    }
                  >
                    {job.status}
                  </strong>
                  <span>
                    {job.city_id} · {job.experiment_id}{" "}
                    {job.dry_run ? "· Dry run only" : ""}
                  </span>
                  <time className="text-xs text-muted">{job.created_utc}</time>
                </div>
                <code className="block text-xs break-all">{job.job_id}</code>
                {job.resumed_from_job_id && (
                  <p className="break-all text-xs">
                    Resumed from {job.resumed_from_job_id}
                  </p>
                )}
                {!job.dry_run && (
                  <div className="text-xs text-soft space-y-1">
                    <p>
                      Stage{" "}
                      {t?.last_stage ?? (running ? "starting" : "unavailable")}{" "}
                      {t?.last_stage_status}
                    </p>
                    <p>
                      {running ? "Worker" : "Recorded stages"} · Wall{" "}
                      {secs(
                        running ? t?.worker_elapsed_sec : t?.elapsed_wall_sec,
                      )}{" "}
                      · CPU {secs(running ? t?.worker_cpu_sec : t?.cpu_sec)} ·{" "}
                      {running ? "RSS" : "Peak RSS"}{" "}
                      {mb(
                        running
                          ? t?.worker_rss_bytes
                          : t?.peak_rss_gb == null
                            ? null
                            : t.peak_rss_gb * 1e9,
                      )}{" "}
                      · Workspace {mb(t?.workspace_bytes)}
                    </p>
                  </div>
                )}
                {job.failure && <p className="text-danger">{job.failure}</p>}
                {job.result && (
                  <p className="break-all text-xs">
                    Verified {job.result.valid_pixels} valid LOS pixels · mm/yr
                    · {job.result.run_id}
                  </p>
                )}
                <details className="text-xs break-all">
                  <summary className="cursor-pointer">
                    Stage log and provenance
                  </summary>
                  <p>Config SHA-256 {job.config_hash}</p>
                  <p>Input SHA-256 {job.input_sha256 ?? "unverified"}</p>
                  {t?.events?.map((e, i) => (
                    <p key={i}>
                      {e.stage} · {e.event}
                    </p>
                  ))}
                </details>
                <div className="flex flex-wrap gap-2">
                  {running && (
                    <Button
                      disabled={busy}
                      onClick={() => void handleCancel(job.job_id)}
                    >
                      <Square size={13} />
                      Cancel
                    </Button>
                  )}
                  {job.resume_stage && !job.successor && (
                    <Button
                      disabled={busy || active}
                      onClick={() => void handleResume(job.job_id)}
                    >
                      Resume ·{" "}
                      {job.resume_stage === "verify_inputs"
                        ? "verify inputs"
                        : "restore unwrap"}
                    </Button>
                  )}
                  {job.result && (
                    <Button onClick={() => void download(job, true)}>
                      Download LOS arrays
                    </Button>
                  )}
                  <Button onClick={() => void download(job)}>
                    Export receipt
                  </Button>
                </div>
              </article>
            );
          })}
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
