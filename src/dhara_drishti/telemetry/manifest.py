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


def _sampled_cpu_hours(samples) -> float | None:
    seconds = list(samples)
    if not seconds or any(value is None for value in seconds):
        return None
    return sum(seconds) / 3600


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
        "compute_cpu_hours": _sampled_cpu_hours(
            stage.cpu_sec for stage in ledger.stages if stage.kind in ("compute", "repackaging")
        ),
    }

    def write_csv(file):
        writer = csv.DictWriter(file, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    _write_atomic(work_dir / "cost_ledger.csv", write_csv)


_LEDGER_FIELDS = (
    "run_id",
    "config_hash",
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
    "compute_cpu_hours",
)


def _opt_float(val) -> float | None:
    if val in (None, "", "None"):
        return None
    return float(val)


def _opt_int(val) -> int | None:
    if val in (None, "", "None"):
        return None
    return int(val)


def _max_opt(values) -> float | None:
    present = [v for v in values if v is not None]
    return max(present) if present else None


def consolidate_stage_telemetry(
    stage_dirs: list[Path] | tuple[Path, ...],
    out_dir: Path,
    *,
    run_id: str,
    config_hash: str,
    stage_labels: list[str] | tuple[str, ...] | None = None,
    cache_state: str = "cold",
    verified_coreg_source: str | None = None,
) -> dict:
    """Merge multi-stage telemetry directories into one unified MOD-02 ledger."""
    if not stage_dirs:
        raise ValueError("stage_dirs must contain at least one telemetry directory")
    if stage_labels is not None and len(stage_labels) != len(stage_dirs):
        raise ValueError("stage_labels length must match stage_dirs length")

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    merged_stages: list[dict] = []
    ledger_rows: list[dict] = []
    for idx, sdir in enumerate(stage_dirs):
        dpath = Path(sdir)
        metrics_file = dpath / "stage_metrics.json"
        if not metrics_file.is_file():
            raise FileNotFoundError(f"Missing stage_metrics.json in {dpath}")
        entries = json.loads(metrics_file.read_text(encoding="utf-8"))
        if not isinstance(entries, list):
            raise ValueError(f"Expected JSON list in {metrics_file}")
        label = stage_labels[idx] if stage_labels is not None else dpath.name
        for entry in entries:
            item = dict(entry)
            item.setdefault("source_stage_dir", label)
            merged_stages.append(item)

        csv_file = dpath / "cost_ledger.csv"
        if csv_file.is_file():
            with csv_file.open(newline="", encoding="utf-8") as fh:
                ledger_rows.extend(csv.DictReader(fh))

    separated = all(s.get("kind") != "combined_staging" for s in merged_stages)
    download_sec = (
        sum(float(s.get("wall_sec") or 0.0) for s in merged_stages if s.get("kind") == "download")
        if separated
        else None
    )
    combined_sec = sum(
        float(s.get("wall_sec") or 0.0)
        for s in merged_stages
        if s.get("kind") == "combined_staging"
    )
    repack_sec = sum(
        float(s.get("wall_sec") or 0.0) for s in merged_stages if s.get("kind") == "repackaging"
    )
    compute_sec = sum(
        float(s.get("wall_sec") or 0.0)
        for s in merged_stages
        if s.get("kind") in ("compute", "repackaging")
    )

    rss_bytes = [
        int(s["peak_rss_bytes"]) for s in merged_stages if s.get("peak_rss_bytes") is not None
    ]
    disk_bytes = [
        int(s["peak_disk_bytes"]) for s in merged_stages if s.get("peak_disk_bytes") is not None
    ]
    raw_bytes = [
        int(s["peak_raw_bytes"]) for s in merged_stages if s.get("peak_raw_bytes") is not None
    ]
    retained_bytes = [
        int(s["peak_retained_bytes"])
        for s in merged_stages
        if s.get("peak_retained_bytes") is not None
    ]

    peak_rss_gb = (
        max(rss_bytes) / 1e9
        if rss_bytes
        else _max_opt(_opt_float(r.get("peak_rss_gb")) for r in ledger_rows)
    )
    peak_scratch_gb = (
        max(disk_bytes) / 1e9
        if disk_bytes
        else _max_opt(_opt_float(r.get("peak_scratch_gb")) for r in ledger_rows)
    )
    raw_staged_gb = (
        max(raw_bytes) / 1e9
        if raw_bytes
        else _max_opt(_opt_float(r.get("raw_staged_gb")) for r in ledger_rows)
    )

    csv_dl_bytes = [_opt_int(r.get("download_bytes")) for r in ledger_rows]
    stage_tx_bytes = [
        int(s["transferred_bytes"]) for s in merged_stages if s.get("transferred_bytes") is not None
    ]
    if any(r.get("raw_download_gb") in (None, "", "None") for r in ledger_rows):
        download_bytes = None
        raw_download_gb = None
    elif stage_tx_bytes:
        download_bytes = sum(stage_tx_bytes)
        raw_download_gb = download_bytes / 1e9
    elif any(v is not None for v in csv_dl_bytes):
        download_bytes = sum(v or 0 for v in csv_dl_bytes)
        raw_download_gb = download_bytes / 1e9
    else:
        download_bytes = 0
        raw_download_gb = 0.0

    retained_output_gb = (
        max(retained_bytes) / 1e9
        if retained_bytes
        else (_max_opt(_opt_float(r.get("retained_output_gb")) for r in ledger_rows) or 0.0)
    )
    cloud_cost = sum(_opt_float(r.get("cloud_credits_or_cost")) or 0.0 for r in ledger_rows)

    consolidated_row = {
        "run_id": run_id,
        "config_hash": config_hash,
        "cache_state": cache_state,
        "verified_coreg_source": verified_coreg_source,
        "download_time_sec": download_sec,
        "combined_staging_sec": combined_sec,
        "repackaging_wall_sec": repack_sec,
        "transfer_repackaging_separated": separated,
        "raw_staged_gb": raw_staged_gb,
        "compute_wall_sec": compute_sec,
        "peak_rss_gb": peak_rss_gb,
        "raw_download_gb": raw_download_gb,
        "download_bytes": download_bytes,
        "peak_scratch_gb": peak_scratch_gb,
        "retained_output_gb": retained_output_gb,
        "cloud_credits_or_cost": cloud_cost,
        "compute_cpu_hours": _sampled_cpu_hours(
            _opt_float(stage.get("cpu_sec"))
            for stage in merged_stages
            if stage.get("kind") in ("compute", "repackaging")
        ),
    }

    stage_breakdown = []
    for entry in merged_stages:
        wall = float(entry.get("wall_sec") or 0.0)
        kind = entry.get("kind")
        share = (
            (100.0 * wall / compute_sec)
            if compute_sec > 0.0 and kind in ("compute", "repackaging")
            else 0.0
        )
        stage_breakdown.append(
            {
                "source_stage_dir": entry.get("source_stage_dir"),
                "stage_name": entry.get("stage_name"),
                "module_id": entry.get("module_id"),
                "kind": kind,
                "status": entry.get("status"),
                "wall_sec": round(wall, 3),
                "cpu_sec": _opt_float(entry.get("cpu_sec")),
                "incomplete_samples": entry.get("incomplete_samples"),
                "compute_share_pct": round(share, 2),
                "peak_rss_gb": round(entry["peak_rss_bytes"] / 1e9, 3)
                if entry.get("peak_rss_bytes") is not None
                else None,
                "peak_scratch_gb": round(entry["peak_disk_bytes"] / 1e9, 3)
                if entry.get("peak_disk_bytes") is not None
                else None,
            }
        )

    summary = {
        "schema_version": "1.0",
        "module_id": "MOD-02",
        "run_id": run_id,
        "config_hash": config_hash,
        "stage_dirs_count": len(stage_dirs),
        "ledger": consolidated_row,
        "stage_breakdown": stage_breakdown,
    }
    write_json(out_path / "stage_metrics.json", merged_stages)
    write_json(out_path / "consolidated_summary.json", summary)

    def write_csv(file):
        writer = csv.DictWriter(file, fieldnames=list(_LEDGER_FIELDS))
        writer.writeheader()
        writer.writerow(consolidated_row)

    _write_atomic(out_path / "cost_ledger.csv", write_csv)
    return summary
