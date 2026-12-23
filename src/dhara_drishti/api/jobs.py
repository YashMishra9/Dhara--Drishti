"""Guarded MOD-07 CPU Processing Centre job registry, preflight, and worker lifecycle."""

from __future__ import annotations

import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from threading import Lock, Thread
from typing import Any, Callable
from uuid import uuid4
from zipfile import BadZipFile

import psutil

from dhara_drishti.acquisition.manifest import sha256_file
from dhara_drishti.config import ConfigValidationError, load_run_config
from dhara_drishti.config.loader import config_payload, parse_pipeline_overrides
from dhara_drishti.orchestrator.unwrap_checkpoint import verify_checkpoint

from .job_evidence import (
    MAX_DISK,
    MAX_RAM,
    MAX_SECONDS,
    SAFE_NAME,
    StagedInputError,
    confined,
    run_dir,
    telemetry,
    validate_result,
    verify_offline,
)

DEFAULT_MIN_FREE_BYTES = 2 * (1024**3)


class JobUnauthorizedError(PermissionError):
    """Raised when processing execution is attempted without valid runner auth."""


class JobNotFoundError(LookupError):
    """Raised when a requested processing job ID does not exist."""


class JobConflictError(ValueError):
    """Raised on duplicate idempotency key / duplicate active config_hash or invalid state."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_yaml_under(directory: Path, stem: str) -> Path:
    clean = stem
    if not re.fullmatch("[a-z0-9_]+", stem):
        raise ConfigValidationError("Invalid config identifier")
    if not clean or "/" in clean or "\\" in clean or ".." in clean:
        raise ConfigValidationError(f"Invalid config identifier: {stem!r}")
    candidate = (directory / f"{clean}.yaml").resolve()
    if not candidate.is_relative_to(directory.resolve()) or not candidate.is_file():
        raise ConfigValidationError(f"Configuration {clean!r} not found under {directory.name}/")
    return candidate


ACTIVE = {"RUNNING", "QUEUED", "CANCEL_REQUESTED"}
TERMINAL = {"COMPLETED", "CANCELLED", "FAILED"}


def _stop_tree(proc):
    """Only signal the managed process and descendants obtained from that process."""
    children = []
    try:
        children = proc.children(recursive=True) if isinstance(proc, psutil.Process) else []
        for child in reversed(children):
            try:
                child.terminate()
            except psutil.NoSuchProcess:
                pass
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except (subprocess.TimeoutExpired, psutil.TimeoutExpired):
            proc.kill()
            proc.wait(timeout=2)
    except psutil.NoSuchProcess:
        pass
    for child in psutil.wait_procs(children, timeout=1)[1]:
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass


class ProcessingJobManager:
    """Thread-safe persistent job controller gating MOD-07 CPU runs."""

    def __init__(
        self,
        repo_root: Path,
        jobs_root: Path | None = None,
        runner_token: str | None = None,
        spawn_fn: Callable[[list[str], Path], Any] | None = None,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.jobs_root = Path(jobs_root or (self.repo_root / "tmp" / "api_jobs")).resolve()
        self.jobs_root.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.jobs_root / "jobs_registry.json"
        self._runner_token = (
            runner_token if runner_token is not None else os.getenv("DHARA_RUNNER_TOKEN")
        )
        self._spawn_fn = spawn_fn
        self._lock = Lock()
        self._procs: dict[str, Any] = {}
        self._jobs = self._load_registry()
        if any(j["status"] in ACTIVE for j in self._jobs.values()):
            for job in self.list_jobs():
                if job["status"] in ACTIVE:
                    Thread(target=self._watch, args=(job["job_id"],), daemon=True).start()

    @contextmanager
    def _transaction(self):
        # Serialize read-modify-replace across API threads and local server processes.
        with self._lock, (self.jobs_root / ".registry.lock").open("a+b") as lock:
            if os.name == "nt":
                import msvcrt

                lock.seek(0)
                # LK_LOCK sleeps a whole second on contention, longer than a small job.
                deadline = time.monotonic() + 10
                while True:
                    try:
                        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                        break
                    except PermissionError:
                        if time.monotonic() >= deadline:
                            raise
                        time.sleep(0.01)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX)
            self._jobs = self._load_registry()
            initial = json.dumps(self._jobs)
            workers = set(self._procs)
            yield
            if initial != json.dumps(self._jobs):
                try:
                    self._save_registry()
                except OSError:
                    # The durable queue entry has no PID. Never leave a worker
                    # outside registry supervision if publishing RUNNING failed.
                    for key in self._procs.keys() - workers:
                        _stop_tree(self._procs.pop(key))
                    raise

    def _load_registry(self) -> dict[str, dict[str, Any]]:
        if not self.registry_path.is_file():
            return {}
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise OSError("Cannot read job registry. Check the jobs volume and backup.") from exc
        if not isinstance(data, dict) or any(
            not isinstance(job, dict)
            or job.get("job_id") != key
            or not SAFE_NAME.fullmatch(key)
            or not key.startswith("job_")
            or job.get("status") not in ACTIVE | TERMINAL
            or not re.fullmatch("[a-f0-9]{64}", str(job.get("config_hash")))
            for key, job in data.items()
        ):
            raise OSError("Invalid job registry. Restore a verified backup before starting.")
        return data

    def _save_registry(self) -> None:
        tmp = self.registry_path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as stream:
            json.dump(self._jobs, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(self.registry_path)

    def authorize(self, authorization_header: str | None) -> None:
        """Fail closed unless DHARA_RUNNER_TOKEN matches Bearer header in constant time."""
        token = (self._runner_token or "").strip()
        if not token:
            raise JobUnauthorizedError(
                "Processing endpoints are locked: configure server DHARA_RUNNER_TOKEN to enable authorised execution."
            )
        header = (authorization_header or "").strip()
        prefix = "Bearer "
        if not header.startswith(prefix):
            raise JobUnauthorizedError("Missing Bearer token in Authorization header.")
        supplied = header[len(prefix) :].strip()
        if not hmac.compare_digest(supplied.encode("utf-8"), token.encode("utf-8")):
            raise JobUnauthorizedError("Invalid processing runner credentials.")

    def _resolve_validated_config(
        self,
        *,
        city_id: str,
        experiment_id: str,
        overrides: dict[str, Any] | None = None,
        input_manifest: str | None = None,
    ):
        city_yaml = _safe_yaml_under(self.repo_root / "configs" / "cities", city_id)
        exp_yaml = _safe_yaml_under(self.repo_root / "configs" / "experiments", experiment_id)
        if (city_id == "synthetic") != (experiment_id == "cpu_fixture"):
            raise ConfigValidationError("The CPU fixture needs the synthetic grid and experiment.")
        allowed = {
            "max_temporal_days",
            "max_perp_baseline_m",
            "pre_unwrap_coherence_min",
            "goldstein_alpha",
            "redundant_k",
        }
        if any(
            k not in allowed or type(v) not in (int, float) or not 0 <= v <= 10000
            for k, v in (overrides or {}).items()
        ):
            raise ConfigValidationError("Use supported numeric pipeline overrides only.")
        try:
            manifest_path = (
                confined(self.repo_root, input_manifest) if input_manifest is not None else None
            )
            if manifest_path and (
                not manifest_path.is_relative_to(self.repo_root / "tmp/processing-inputs")
                or manifest_path.suffix != ".json"
            ):
                raise ValueError("Input outside offline root")
            parsed = parse_pipeline_overrides([f"{k}={v}" for k, v in (overrides or {}).items()])
            cfg = load_run_config(
                city_yaml, exp_yaml, overrides=parsed, input_manifest=manifest_path
            )
        except (ValueError, OSError, TypeError) as exc:
            raise ConfigValidationError(
                "Invalid processing configuration or offline manifest path."
            ) from exc
        return city_yaml, exp_yaml, cfg

    def preflight_job(
        self,
        *,
        city_id: str,
        experiment_id: str,
        overrides: dict[str, Any] | None = None,
        input_manifest: str | None = None,
        min_free_bytes: int = DEFAULT_MIN_FREE_BYTES,
    ) -> dict[str, Any]:
        """Validate config, input manifest, disk floor, RAM, and CPU without mutating state."""
        warnings: list[str] = []
        errors: list[str] = []
        city_yaml, exp_yaml, cfg = self._resolve_validated_config(
            city_id=city_id,
            experiment_id=experiment_id,
            overrides=overrides,
            input_manifest=input_manifest,
        )
        manifest_exists = cfg.input_manifest.is_file()
        mode = None
        digest = None
        if manifest_exists:
            try:
                mode = verify_offline(cfg, self.repo_root)
                digest = sha256_file(cfg.input_manifest)
            except StagedInputError as exc:
                errors.append(str(exc))
            except (
                ValueError,
                TypeError,
                IndexError,
                KeyError,
                OSError,
                RuntimeError,
                OverflowError,
                EOFError,
                BadZipFile,
            ):
                errors.append(
                    "Local inputs are invalid, unsupported, disconnected, or failed SHA-256 verification. Acquisition is disabled."
                )
        if not manifest_exists:
            errors.append(f"Input manifest missing: {cfg.input_manifest.name}")

        vm = psutil.virtual_memory()
        disk = shutil.disk_usage(self.jobs_root)
        if not psutil.cpu_count():
            errors.append("No CPU available")
        if os.getenv("DHARA_DRY_RUN_ONLY") == "1":
            errors.append("This host is restricted to dry runs.")
        min_free_bytes = max(min_free_bytes, DEFAULT_MIN_FREE_BYTES) + MAX_DISK
        if disk.free < min_free_bytes:
            errors.append(
                f"Free disk ({disk.free / 1e9:.2f} GB) below required floor ({min_free_bytes / 1e9:.2f} GB)."
            )
        if vm.available < 2 * (1024**3):
            errors.append("At least 2 GiB available RAM is required.")
        if cfg.pipeline.unwrapper == "tophu" and os.name != "posix":
            warnings.append(
                "Real InSAR execution requires Linux/WSL2 POSIX tools; CPU Python smoke supported everywhere."
            )

        return {
            "ready": len(errors) == 0,
            "city_id": cfg.city.city_id,
            "experiment_id": cfg.experiment_id,
            "experiment_config_id": exp_yaml.stem,
            "config_hash": cfg.config_hash,
            "city_config": city_yaml.relative_to(self.repo_root).as_posix(),
            "experiment_config": exp_yaml.relative_to(self.repo_root).as_posix(),
            "input_manifest_present": manifest_exists,
            "input_mode": mode,
            "input_sha256": digest,
            "limits": {
                "cpu_threads": 1,
                "worker_rss_bytes": MAX_RAM,
                "workspace_bytes": MAX_DISK,
                "minimum_free_bytes": min_free_bytes,
                "timeout_sec": MAX_SECONDS,
            },
            "cpu_logical": psutil.cpu_count(),
            "cpu_physical": psutil.cpu_count(logical=False),
            "ram_total_gb": round(vm.total / 1e9, 2),
            "ram_available_gb": round(vm.available / 1e9, 2),
            "disk_free_gb": round(disk.free / 1e9, 2),
            "warnings": warnings,
            "errors": errors,
        }

    def _worker(self, job):
        proc = self._procs.get(job["job_id"])
        if proc is not None:
            return proc
        if job.get("pid") and job.get("birth"):
            try:
                proc = psutil.Process(job["pid"])
                if (
                    proc.create_time() == job["birth"]
                    and str(self.jobs_root / job["job_id"]) in proc.cmdline()
                ):
                    return proc
            except psutil.Error:
                pass
        return None

    def _refresh_status(self, job):
        if job["status"] not in ACTIVE:
            self._procs.pop(job["job_id"], None)
            return dict(job)
        folder = confined(self.jobs_root, job["job_id"])
        proc = self._worker(job)
        info = telemetry(folder)
        previous = job.get("telemetry", {})
        for name in ("worker_elapsed_sec", "worker_cpu_sec", "worker_rss_bytes"):
            if name in previous:
                info[name] = previous[name]
        job["telemetry"] = info
        rc = proc.poll() if hasattr(proc, "poll") else None
        running = proc is not None and rc is None
        if job["status"] == "CANCEL_REQUESTED":
            if running:
                _stop_tree(proc)
            self._procs.pop(job["job_id"], None)
            job.update(status="CANCELLED", finished_utc=_utc_now(), telemetry=telemetry(folder))
            self._resume_state(job)
            return dict(job)
        if running and isinstance(proc, psutil.Process):
            try:
                tree = [proc, *proc.children(recursive=True)]
                rss = sum(p.memory_info().rss for p in tree)
                cpu = sum(sum(p.cpu_times()[:2]) for p in tree)
                elapsed = time.time() - job["birth"]
                info.update(worker_elapsed_sec=elapsed, worker_cpu_sec=cpu, worker_rss_bytes=rss)
                job["peak_worker_rss_bytes"] = max(job.get("peak_worker_rss_bytes", 0), rss)
                if (
                    rss > MAX_RAM
                    or elapsed > MAX_SECONDS
                    or info["workspace_bytes"] > MAX_DISK
                    or shutil.disk_usage(folder).free < DEFAULT_MIN_FREE_BYTES
                ):
                    _stop_tree(proc)
                    job["failure"] = "Worker exceeded the memory, disk or runtime limit."
                    running = False
            except psutil.NoSuchProcess:
                # An exit between poll and RSS sampling must not lose the exit code.
                if hasattr(proc, "poll"):
                    rc = proc.poll()
                    running = rc is None
                else:
                    running = proc.is_running()
                    if not running:
                        # A reattached observer has no exit code. Apply the same
                        # full artifact checks as recovery after a restart.
                        proc = None
        if running:
            return dict(job)
        # Final ledger files can appear during the last sample.
        info.update(telemetry(folder))
        if job.get("birth"):
            info["worker_elapsed_sec"] = max(0, time.time() - job["birth"])
        self._procs.pop(job["job_id"], None)
        job.update(exit_code=rc, finished_utc=_utc_now(), status="FAILED")
        try:
            if (rc == 0 or proc is None) and not job.get("failure"):
                job["result"] = validate_result(folder, job)
                job["status"] = "COMPLETED"
            elif not job.get("failure"):
                job["failure"] = (
                    "Worker interrupted or exited unsuccessfully. Inspect the last recorded stage."
                )
        except (BadZipFile, ValueError, KeyError, OSError, TypeError, IndexError, EOFError):
            job["failure"] = "Worker exited without a valid LOS product and matching provenance."
        self._resume_state(job)
        return dict(job)

    def _resume_state(self, job):
        if job["status"] not in {"FAILED", "CANCELLED"}:
            return
        folder = self.jobs_root / job["job_id"]
        work = run_dir(folder)
        if (work / "checkpoint.json").exists():
            try:
                verify_checkpoint(work, job["config_hash"], job["input_sha256"])
                job["checkpoint_sha256"] = sha256_file(work / "checkpoint.json")
                job["resume_stage"] = "estimate_deformation"
            except (ValueError, OSError, KeyError, TypeError):
                pass
        elif not any(
            e["stage"] in {"interferometry_and_unwrap", "prepare_and_coregister", "restore_unwrap"}
            for e in job["telemetry"].get("events", [])
        ) and not job.get("resumed_from_job_id"):
            job["resume_stage"] = "verify_inputs"

    def _watch(self, job_id):
        while True:
            time.sleep(0.2)
            if (
                self._jobs.get(job_id, {}).get("status") in TERMINAL
                or not self.registry_path.exists()
            ):
                return
            with self._transaction():
                if self._refresh_status(self._jobs[job_id])["status"] not in ACTIVE:
                    return

    def submit_job(
        self,
        *,
        city_id: str,
        experiment_id: str,
        overrides: dict[str, Any] | None = None,
        input_manifest: str | None = None,
        idempotency_key: str | None = None,
        force_cold_cache: bool = False,
        dry_run: bool = False,
        expected_input_sha256: str | None = None,
        expected_config_hash: str | None = None,
        _prior: str | None = None,
    ) -> dict[str, Any]:
        requested_ns = time.time_ns()
        args = dict(
            city_id=city_id,
            experiment_id=experiment_id,
            overrides=overrides,
            input_manifest=input_manifest,
        )
        if not dry_run and os.getenv("DHARA_DRY_RUN_ONLY") == "1":
            raise JobUnauthorizedError("Live processing disabled on this host.")
        preflight = self.preflight_job(**args)
        if not dry_run and not preflight["ready"]:
            raise JobConflictError("; ".join(preflight["errors"]))
        if force_cold_cache and preflight["input_mode"] == "staged_coreg":
            raise JobConflictError("A staged stack cannot be treated as cold acquisition.")
        if (expected_config_hash and expected_config_hash != preflight["config_hash"]) or (
            expected_input_sha256 and expected_input_sha256 != preflight["input_sha256"]
        ):
            raise JobConflictError("Preflight changed. Check the configuration and inputs again.")
        city, experiment, cfg = self._resolve_validated_config(**args)
        snapshot = json.dumps(config_payload(cfg), sort_keys=True).encode()
        key = sha256(idempotency_key.encode()).hexdigest() if idempotency_key else None
        with self._transaction():
            for existing in self._jobs.values():
                if key and (
                    existing.get("request_digest") == key
                    or existing.get("idempotency_key") == idempotency_key
                ):
                    raise JobConflictError("Duplicate submission.")
                # A competing submit may have finished while this one checked its inputs.
                if (
                    not dry_run
                    and not existing.get("dry_run")
                    and existing["config_hash"] == cfg.config_hash
                    and requested_ns <= existing.get("claimed_ns", 0) <= time.time_ns()
                ):
                    raise JobConflictError("An overlapping request already claimed this job.")
                if _prior and existing.get("resumed_from_job_id") == _prior:
                    raise JobConflictError("Already resumed. Inspect the successor job.")
                if (
                    not dry_run
                    and existing["status"] in ACTIVE
                    and self._refresh_status(existing)["status"] in ACTIVE
                ):
                    raise JobConflictError("A worker is already running.")
            restore = None
            if _prior:
                prior = self._jobs[_prior]
                parent = confined(self.jobs_root, _prior)
                try:
                    if (
                        prior["status"] not in {"FAILED", "CANCELLED"}
                        or not prior.get("resume_stage")
                        or prior["config_hash"] != cfg.config_hash
                        or prior["input_sha256"] != preflight["input_sha256"]
                        or (parent / "request.json").read_bytes() != snapshot
                        or sha256_file(parent / "source.json") != prior["input_sha256"]
                    ):
                        raise ValueError
                    if prior["resume_stage"] == "estimate_deformation":
                        restore = run_dir(parent)
                        if sha256_file(restore / "checkpoint.json") != prior["checkpoint_sha256"]:
                            raise ValueError
                        verify_checkpoint(restore, cfg.config_hash, prior["input_sha256"])
                    elif prior["resume_stage"] != "verify_inputs":
                        raise ValueError
                except (ValueError, KeyError, TypeError, OSError) as exc:
                    raise JobConflictError(
                        "Incompatible or damaged checkpoint or request."
                    ) from exc
            job_id = "job_" + uuid4().hex
            folder = confined(self.jobs_root, job_id)
            folder.mkdir()
            (folder / "request.json").write_bytes(snapshot)
            if preflight["input_sha256"]:
                source = cfg.input_manifest.read_bytes()
                if (
                    cfg.config_hash != preflight["config_hash"]
                    or sha256(source).hexdigest() != preflight["input_sha256"]
                ):
                    raise JobConflictError("Configuration or input changed during preflight.")
                (folder / "source.json").write_bytes(source)
            job = {
                k: preflight[k]
                for k in (
                    "city_id",
                    "experiment_id",
                    "experiment_config_id",
                    "city_config",
                    "experiment_config",
                    "config_hash",
                    "input_mode",
                    "input_sha256",
                )
            }
            job.update(
                job_id=job_id,
                overrides=overrides or {},
                input_manifest=input_manifest,
                request_digest=key,
                force_cold_cache=force_cold_cache,
                dry_run=dry_run,
                status="COMPLETED" if dry_run else "QUEUED",
                created_utc=_utc_now(),
                claimed_ns=time.time_ns(),
                finished_utc=_utc_now() if dry_run else None,
                exit_code=0 if dry_run else None,
                preflight=preflight,
                telemetry={},
                resumed_from_job_id=_prior,
            )
            self._jobs[job_id] = job
            if _prior:
                self._jobs[_prior]["successor"] = job_id
            if dry_run:
                return dict(job)
            cmd = [
                sys.executable,
                str(self.repo_root / "scripts/run_pipeline.py"),
                str(city),
                str(experiment),
                "--output-dir",
                str(folder),
                "--input-manifest",
                str(cfg.input_manifest),
                "--job-config-hash",
                cfg.config_hash,
                "--job-input-sha256",
                job["input_sha256"],
            ]
            if restore:
                cmd.extend(["--resume-unwrap", str(restore)])
            if force_cold_cache:
                cmd.append("--force-cold-cache")
            for k, v in (overrides or {}).items():
                cmd.extend(["--set", f"{k}={v}"])
            self._save_registry()
            try:
                proc = self._spawn_fn(cmd, folder) if self._spawn_fn else self._spawn(cmd)
                self._procs[job_id] = proc
                job.update(status="RUNNING", started_utc=_utc_now())
                if isinstance(proc, psutil.Process):
                    job.update(pid=proc.pid, birth=proc.create_time())
                    Thread(target=self._watch, args=(job_id,), daemon=True).start()
            except (psutil.Error, OSError):
                if job_id in self._procs:
                    _stop_tree(self._procs.pop(job_id))
                job.update(
                    status="FAILED", failure="Worker could not start.", finished_utc=_utc_now()
                )
                self._resume_state(job)
            return dict(job)

    def _spawn(self, cmd):
        keep = {
            "PATH",
            "SYSTEMROOT",
            "TEMP",
            "TMP",
            "HOME",
            "USERPROFILE",
            "WINDIR",
            "PROGRAMFILES",
            "LANG",
            "GDAL_DATA",
            "VIRTUAL_ENV",
            "CONDA_PREFIX",
        }
        env = {k: v for k, v in os.environ.items() if k.upper() in keep}
        for name in ("PROJ_LIB", "PROJ_DATA"):
            if os.getenv(name) and (Path(os.environ[name]) / "proj.db").is_file():
                env[name] = os.environ[name]
        env.update(
            PYTHONPATH=str(self.repo_root / "src"),
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            NUMEXPR_NUM_THREADS="1",
        )
        return psutil.Popen(
            cmd,
            cwd=self.repo_root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            start_new_session=os.name == "posix",
        )

    def _lookup(self, job_id):
        if job_id not in self._jobs:
            raise JobNotFoundError("Unknown job.")
        return self._jobs[job_id]

    def get_job(self, job_id):
        with self._transaction():
            return self._refresh_status(self._lookup(job_id))

    def list_jobs(self):
        with self._transaction():
            return [self._refresh_status(job) for job in reversed(self._jobs.values())]

    def cancel_job(self, job_id):
        with self._transaction():
            job = self._lookup(job_id)
            if self._refresh_status(job)["status"] not in ACTIVE:
                raise JobConflictError("Only active jobs can be cancelled.")
            job["status"] = "CANCEL_REQUESTED"
            self._save_registry()
            return self._refresh_status(job)

    def resume_job(self, job_id):
        prior = self.get_job(job_id)
        if not prior.get("resume_stage") or prior.get("successor"):
            raise JobConflictError("No unused compatible checkpoint.")
        return self.submit_job(
            city_id=prior["city_id"],
            experiment_id=prior["experiment_config_id"],
            overrides=prior["overrides"],
            input_manifest=prior["input_manifest"],
            _prior=job_id,
        )

    def artifact(self, job_id, key):
        job = self.get_job(job_id)
        if job["status"] != "COMPLETED" or key != "arrays_npz" or not job.get("result"):
            raise JobNotFoundError("No such output.")
        item = job["result"]["artifacts"][key]
        path = confined(run_dir(confined(self.jobs_root, job_id)), item["file"])
        if path.suffix != ".npz" or not path.is_file() or sha256_file(path) != item["sha256"]:
            raise JobConflictError("Output unavailable or checksum changed.")
        return path
