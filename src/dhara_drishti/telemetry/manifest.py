"""Persist per-run telemetry and the runtime environment."""

import csv
import json
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict
from importlib.metadata import distributions
from pathlib import Path
from tempfile import NamedTemporaryFile

import psutil

from .logger import TelemetryIOError
from .profiler import CostLedger


def hardware_snapshot(path: Path) -> dict:
    release = platform.release()
    manager = os.environ.get("CONDA_EXE") or os.environ.get("MAMBA_EXE")
    manager = manager or shutil.which("conda") or shutil.which("micromamba")
    manager_version = None
    if manager:
        try:
            result = subprocess.run(
                [manager, "--version"], capture_output=True, text=True, timeout=5, check=True
            )
            manager_version = result.stdout.strip() or result.stderr.strip() or None
        except (OSError, subprocess.SubprocessError):
            pass
    return {
        "platform": platform.platform(),
        "kernel_release": release,
        "wsl": bool(os.getenv("WSL_DISTRO_NAME")) or "microsoft" in release.lower(),
        "wsl_distribution": os.getenv("WSL_DISTRO_NAME"),
        "conda_environment": os.getenv("CONDA_DEFAULT_ENV"),
        "environment_manager_version": manager_version,
        "python": sys.version,
        "processor": platform.processor(),
        "cpu_logical": psutil.cpu_count(),
        "cpu_physical": psutil.cpu_count(logical=False),
        "ram_bytes": psutil.virtual_memory().total,
        "disk_free_bytes": shutil.disk_usage(path).free,
        "software_versions": {
            p.metadata["Name"]: p.version for p in distributions() if p.metadata["Name"]
        },
    }


def _write_atomic(path: Path, write) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            write(stream)
        temporary.replace(path)
    except OSError as exc:
        raise TelemetryIOError(f"Could not write telemetry to {path}") from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_json(path: Path, value) -> None:
    _write_atomic(
        path, lambda stream: stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")
    )


def write_telemetry(work_dir: Path, ledger: CostLedger) -> None:
    write_json(work_dir / "hardware_env.json", ledger.hardware_snapshot)
    write_json(work_dir / "stage_metrics.json", [asdict(stage) for stage in ledger.stages])
    row = {
        "run_id": ledger.run_id,
        "config_hash": ledger.config_hash,
        **{
            name: getattr(ledger, name)
            for name in (
                "cache_state",
                "verified_coreg_source",
                "download_time_sec",
                "combined_staging_sec",
                "repackaging_wall_sec",
                "transfer_repackaging_separated",
                "raw_staged_gb",
                "compute_wall_sec",
                "peak_rss_gb",
                "raw_download_gb",
                "download_bytes",
                "peak_scratch_gb",
                "retained_output_gb",
                "cloud_credits_or_cost",
            )
        },
    }

    def write_csv(file):
        writer = csv.DictWriter(file, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    _write_atomic(work_dir / "cost_ledger.csv", write_csv)
