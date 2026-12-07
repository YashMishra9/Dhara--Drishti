"""Persist per-run telemetry and the runtime environment."""

import csv
import json
import platform
import shutil
import sys
from dataclasses import asdict
from importlib.metadata import distributions
from pathlib import Path

import psutil

from .profiler import CostLedger


def hardware_snapshot(path: Path) -> dict:
    return {
        "platform": platform.platform(),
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


def write_json(path: Path, value) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def write_telemetry(work_dir: Path, ledger: CostLedger) -> None:
    write_json(work_dir / "hardware_env.json", ledger.hardware_snapshot)
    write_json(work_dir / "stage_metrics.json", [asdict(stage) for stage in ledger.stages])
    row = {
        "run_id": ledger.run_id,
        "config_hash": ledger.config_hash,
        **{
            name: getattr(ledger, name)
            for name in (
                "download_time_sec",
                "compute_wall_sec",
                "peak_rss_gb",
                "raw_download_gb",
                "peak_scratch_gb",
                "retained_output_gb",
                "cloud_credits_or_cost",
            )
        },
    }
    with (work_dir / "cost_ledger.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
