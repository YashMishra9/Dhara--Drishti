"""Guarded MOD-07 CPU Processing Centre job registry, preflight, and worker lifecycle."""

from __future__ import annotations

import hmac
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Callable
from uuid import uuid4

import psutil

from dhara_drishti.config import ConfigValidationError, load_run_config
from dhara_drishti.config.loader import parse_pipeline_overrides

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
    clean = stem.strip()
    if not clean or "/" in clean or "\\" in clean or ".." in clean:
        raise ConfigValidationError(f"Invalid config identifier: {stem!r}")
    candidate = (directory / f"{clean}.yaml").resolve()
    if not candidate.is_relative_to(directory.resolve()) or not candidate.is_file():
        raise ConfigValidationError(f"Configuration {clean!r} not found under {directory.name}/")
    return candidate


def _tail_stage_telemetry(work_dir: Path) -> dict[str, Any]:
    """Read live stage progress & resource telemetry from an active/completed MOD-07 dir."""
    stages: list[dict[str, Any]] = []
    if work_dir.is_dir():
        for events_path in work_dir.rglob("stage_events.jsonl"):
            for raw_line in events_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if line:
                    try:
                        stages.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
            break
    summary_data: dict[str, Any] = {}
    if work_dir.is_dir():
        for summary_path in work_dir.rglob("run_summary.json"):
            try:
                summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                summary_data = {}
            break

    wall_total = sum(float(s.get("wall_sec") or 0.0) for s in stages)
    cpu_samples = [s.get("cpu_sec") for s in stages if s.get("cpu_sec") is not None]
    rss_samples = [s.get("peak_rss_bytes") or 0 for s in stages]
    disk_samples = [s.get("peak_disk_bytes") or 0 for s in stages]
    return {
        "stages_completed": [s.get("stage_name") for s in stages if s.get("status") == "COMPLETED"],
        "last_stage": stages[-1].get("stage_name") if stages else None,
        "last_stage_status": stages[-1].get("status") if stages else None,
        "elapsed_wall_sec": round(wall_total, 3),
        "cpu_sec": round(sum(float(x) for x in cpu_samples), 3) if cpu_samples else None,
        "peak_rss_gb": round(max(rss_samples) / 1e9, 4) if rss_samples else None,
        "peak_disk_gb": round(max(disk_samples) / 1e9, 4) if disk_samples else None,
        "cache_state": summary_data.get("cache_state"),
        "transfer_repackaging_separated": summary_data.get("transfer_repackaging_separated"),
        "failed_stage": summary_data.get("failed_stage"),
        "error_message": summary_data.get("error_message"),
    }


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
        self._jobs: dict[str, dict[str, Any]] = self._load_registry()

    def _load_registry(self) -> dict[str, dict[str, Any]]:
        if not self.registry_path.is_file():
            return {}
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise OSError("Cannot read job registry. Check the jobs volume and backup.") from exc
        if not isinstance(data, dict) or any(
            not isinstance(job, dict) or job.get("job_id") != key for key, job in data.items()
        ):
            raise OSError("Invalid job registry. Restore a verified backup before starting.")
        return data

    def _save_registry(self) -> None:
        tmp = self.registry_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._jobs, indent=2) + "\n", encoding="utf-8")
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
        override_strs = [f"{k}={v}" for k, v in (overrides or {}).items()]
        parsed_overrides = parse_pipeline_overrides(override_strs) if override_strs else {}
        manifest_path: Path | None = None
        if input_manifest:
            candidate = Path(input_manifest)
            if not candidate.is_absolute():
                candidate = (self.repo_root / candidate).resolve()
            else:
                candidate = candidate.resolve()
            if not candidate.is_relative_to(self.repo_root):
                raise ConfigValidationError(
                    "input_manifest must reside within the repository workspace."
                )
            manifest_path = candidate
        return (
            city_yaml,
            exp_yaml,
            load_run_config(
                city_yaml, exp_yaml, overrides=parsed_overrides, input_manifest=manifest_path
            ),
        )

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
        if not manifest_exists:
            errors.append(f"Input manifest missing: {cfg.input_manifest.name}")

        vm = psutil.virtual_memory()
        disk = shutil.disk_usage(self.jobs_root)
        if disk.free < min_free_bytes:
            errors.append(
                f"Free disk ({disk.free / 1e9:.2f} GB) below required floor ({min_free_bytes / 1e9:.2f} GB)."
            )
        if vm.available < 2 * (1024**3):
            warnings.append("Available system RAM is below 2 GB; large stacks may swap.")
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
            "cpu_logical": psutil.cpu_count(),
            "cpu_physical": psutil.cpu_count(logical=False),
            "ram_total_gb": round(vm.total / 1e9, 2),
            "ram_available_gb": round(vm.available / 1e9, 2),
            "disk_free_gb": round(disk.free / 1e9, 2),
            "warnings": warnings,
            "errors": errors,
        }

    def _refresh_status(self, job: dict[str, Any]) -> dict[str, Any]:
        job_id = job["job_id"]
        proc = self._procs.get(job_id)
        if proc is not None:
            rc = proc.poll()
            if rc is not None:
                self._procs.pop(job_id, None)
                if job["status"] == "CANCEL_REQUESTED":
                    job["status"] = "CANCELLED"
                elif rc == 0:
                    job["status"] = "COMPLETED"
                else:
                    job["status"] = "FAILED"
                job["finished_utc"] = _utc_now()
                job["exit_code"] = rc
        job["telemetry"] = _tail_stage_telemetry(self.jobs_root / job_id)
        return dict(job)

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
    ) -> dict[str, Any]:
        """Validate, check duplicates, and launch or record a MOD-07 processing job."""
        preflight = self.preflight_job(
            city_id=city_id,
            experiment_id=experiment_id,
            overrides=overrides,
            input_manifest=input_manifest,
        )
        if not preflight["ready"] and not dry_run:
            raise JobConflictError("; ".join(preflight["errors"]))

        if not dry_run and os.getenv("DHARA_DRY_RUN_ONLY") == "1":
            raise JobUnauthorizedError("Live processing disabled on this host.")
        with self._lock:
            if idempotency_key:
                for existing in self._jobs.values():
                    if existing.get("idempotency_key") == idempotency_key:
                        raise JobConflictError(
                            f"Duplicate submission for idempotency_key={idempotency_key!r} "
                            f"(existing job {existing['job_id']}, status={existing['status']})."
                        )
            for existing in self._jobs.values():
                self._refresh_status(existing)
                if (
                    existing["status"] in ("QUEUED", "RUNNING", "CANCEL_REQUESTED")
                    and existing["config_hash"] == preflight["config_hash"]
                    and existing["city_id"] == preflight["city_id"]
                ):
                    raise JobConflictError(
                        f"Active job {existing['job_id']} already running with config_hash={preflight['config_hash'][:12]}."
                    )

            job_id = f"job_{preflight['city_id']}_{preflight['experiment_id']}_{uuid4().hex[:10]}"
            job_dir = (self.jobs_root / job_id).resolve()
            job_dir.mkdir(parents=True, exist_ok=True)
            log_path = job_dir / "runner.log"

            record: dict[str, Any] = {
                "job_id": job_id,
                "city_id": preflight["city_id"],
                "experiment_id": preflight["experiment_id"],
                "experiment_config_id": preflight["experiment_config_id"],
                "config_hash": preflight["config_hash"],
                "city_config": preflight["city_config"],
                "experiment_config": preflight["experiment_config"],
                "overrides": overrides or {},
                "input_manifest": input_manifest,
                "force_cold_cache": force_cold_cache,
                "idempotency_key": idempotency_key,
                "dry_run": dry_run,
                "status": "COMPLETED" if dry_run else "RUNNING",
                "created_utc": _utc_now(),
                "finished_utc": _utc_now() if dry_run else None,
                "exit_code": 0 if dry_run else None,
                "preflight": preflight,
                "telemetry": {},
            }

            if not dry_run:
                cmd = [
                    sys.executable,
                    str(self.repo_root / "scripts" / "run_pipeline.py"),
                    str(self.repo_root / preflight["city_config"]),
                    str(self.repo_root / preflight["experiment_config"]),
                    "--output-dir",
                    str(job_dir),
                ]
                if force_cold_cache:
                    cmd.append("--force-cold-cache")
                if input_manifest:
                    cmd.extend(["--input-manifest", input_manifest])
                for k, v in (overrides or {}).items():
                    cmd.extend(["--set", f"{k}={v}"])
                if self._spawn_fn is not None:
                    proc = self._spawn_fn(cmd, job_dir)
                else:
                    with log_path.open("w", encoding="utf-8") as log_fh:
                        proc = subprocess.Popen(
                            cmd,
                            cwd=str(self.repo_root),
                            stdout=log_fh,
                            stderr=subprocess.STDOUT,
                        )
                self._procs[job_id] = proc

            self._jobs[job_id] = record
            self._save_registry()
            return self._refresh_status(record)

    def get_job(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            if job_id not in self._jobs:
                raise JobNotFoundError(f"Unknown job_id: {job_id!r}")
            updated = self._refresh_status(self._jobs[job_id])
            self._jobs[job_id] = updated
            self._save_registry()
            return updated

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            items = [self._refresh_status(j) for j in self._jobs.values()]
            for item in items:
                self._jobs[item["job_id"]] = item
            self._save_registry()
            return sorted(items, key=lambda r: r["created_utc"], reverse=True)

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            if job_id not in self._jobs:
                raise JobNotFoundError(f"Unknown job_id: {job_id!r}")
            job = self._jobs[job_id]
            proc = self._procs.get(job_id)
            if proc is not None and proc.poll() is None:
                job["status"] = "CANCEL_REQUESTED"
                proc.terminate()
                try:
                    proc.wait(timeout=3.0)
                    job["status"] = "CANCELLED"
                    job["exit_code"] = proc.returncode
                    job["finished_utc"] = _utc_now()
                    self._procs.pop(job_id, None)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    job["status"] = "CANCELLED"
                    job["finished_utc"] = _utc_now()
                    self._procs.pop(job_id, None)
            elif job["status"] in ("QUEUED", "RUNNING"):
                job["status"] = "CANCELLED"
                job["finished_utc"] = _utc_now()
            self._save_registry()
            return self._refresh_status(job)

    def resume_job(self, job_id: str) -> dict[str, Any]:
        """Re-submit a FAILED or CANCELLED job only if its config_hash remains identical."""
        prior = self.get_job(job_id)
        if prior["status"] not in ("FAILED", "CANCELLED"):
            raise JobConflictError(
                f"Only FAILED or CANCELLED jobs can be resumed (current status={prior['status']})."
            )
        exp_spec = prior.get("experiment_config_id") or Path(prior["experiment_config"]).stem
        preflight = self.preflight_job(
            city_id=prior["city_id"],
            experiment_id=exp_spec,
            overrides=prior.get("overrides"),
            input_manifest=prior.get("input_manifest"),
        )
        if preflight["config_hash"] != prior["config_hash"]:
            raise JobConflictError(
                "Configuration or input manifest changed since original run; resume refused to preserve provenance."
            )
        resumed = self.submit_job(
            city_id=prior["city_id"],
            experiment_id=exp_spec,
            overrides=prior.get("overrides"),
            input_manifest=prior.get("input_manifest"),
            force_cold_cache=prior.get("force_cold_cache", False),
            dry_run=prior.get("dry_run", False),
        )
        with self._lock:
            self._jobs[resumed["job_id"]]["resumed_from_job_id"] = job_id
            self._save_registry()
            return dict(self._jobs[resumed["job_id"]])
