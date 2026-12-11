"""Unit tests for MOD-02 multi-stage telemetry consolidation."""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

from dhara_drishti.telemetry.manifest import (
    consolidate_stage_telemetry,
    hardware_snapshot,
    write_telemetry,
)
from dhara_drishti.telemetry.profiler import CostLedger, StageMetrics

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "consolidate_telemetry.py"


def test_consolidate_stage_telemetry_preserves_download_compute_separation(tmp_path: Path) -> None:
    s1 = tmp_path / "stage1"
    s2 = tmp_path / "stage2"
    s1.mkdir()
    s2.mkdir()

    l1 = CostLedger(
        "run_s1",
        "h1",
        hardware_snapshot(s1),
        stages=[
            StageMetrics(
                "burst_download",
                "MOD-03",
                "download",
                wall_sec=50.0,
                cpu_sec=10.0,
                peak_rss_bytes=200_000_000,
                peak_disk_bytes=1_000_000_000,
                transferred_bytes=500_000_000,
                status="COMPLETED",
            ),
            StageMetrics(
                "prepare_and_coregister",
                "MOD-04",
                "compute",
                wall_sec=300.0,
                cpu_sec=1200.0,
                peak_rss_bytes=1_200_000_000,
                peak_disk_bytes=12_000_000_000,
                status="COMPLETED",
            ),
        ],
    )
    l1.record_transfer(500_000_000)
    write_telemetry(s1, l1)

    l2 = CostLedger(
        "run_s2",
        "h2",
        hardware_snapshot(s2),
        stages=[
            StageMetrics(
                "filtering_unwrapping",
                "MOD-05",
                "compute",
                wall_sec=700.0,
                cpu_sec=600.0,
                peak_rss_bytes=1_500_000_000,
                peak_disk_bytes=25_000_000_000,
                status="COMPLETED",
            )
        ],
    )
    l2.stages.append(StageMetrics("nested_detail", "MOD-05", "detail", cpu_sec=900.0))
    write_telemetry(s2, l2)

    out_dir = tmp_path / "merged"
    summary = consolidate_stage_telemetry(
        [s1, s2],
        out_dir,
        run_id="delhi_B0_merged",
        config_hash="cfghash",
    )

    ledger = summary["ledger"]
    assert ledger["transfer_repackaging_separated"] is True
    assert ledger["download_time_sec"] == 50.0
    assert ledger["compute_wall_sec"] == 1000.0
    assert ledger["compute_cpu_hours"] == 0.5
    assert summary["stage_breakdown"][1]["cpu_sec"] == 1200.0
    assert ledger["download_bytes"] == 500_000_000
    assert ledger["peak_rss_gb"] == 1.5
    assert ledger["peak_scratch_gb"] == 25.0

    shares = {row["stage_name"]: row["compute_share_pct"] for row in summary["stage_breakdown"]}
    assert shares["burst_download"] == 0.0
    assert shares["prepare_and_coregister"] == 30.0
    assert shares["filtering_unwrapping"] == 70.0

    with (out_dir / "cost_ledger.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    assert rows[0]["run_id"] == "delhi_B0_merged"
    assert rows[0]["compute_cpu_hours"] == "0.5"

    cli_out = tmp_path / "merged_cli"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(cli_out),
            str(s1),
            str(s2),
            "--run-id",
            "cli_run",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert (cli_out / "consolidated_summary.json").is_file()
    assert len(json.loads((cli_out / "stage_metrics.json").read_text(encoding="utf-8"))) == 4

    metrics_path = s2 / "stage_metrics.json"
    entries = json.loads(metrics_path.read_text(encoding="utf-8"))
    del entries[0]["cpu_sec"]
    metrics_path.write_text(json.dumps(entries), encoding="utf-8")
    incomplete = consolidate_stage_telemetry([s1, s2], out_dir, run_id="legacy", config_hash="h")
    assert incomplete["ledger"]["compute_cpu_hours"] is None
    assert incomplete["stage_breakdown"][2]["cpu_sec"] is None
