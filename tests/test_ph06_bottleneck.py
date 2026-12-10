"""Unit tests for PH-06 empirical bottleneck diagnostic script."""

from __future__ import annotations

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
SCRIPT = REPO_ROOT / "scripts" / "diagnose_ph06_bottleneck.py"


def test_diagnose_ph06_bottleneck_identifies_unwrapping_and_emits_d3_levers(tmp_path: Path) -> None:
    s1 = tmp_path / "s1"
    s2 = tmp_path / "s2"
    merged = tmp_path / "merged"
    s1.mkdir()
    s2.mkdir()

    write_telemetry(
        s1,
        CostLedger(
            "r1",
            "h1",
            hardware_snapshot(s1),
            stages=[
                StageMetrics(
                    "prepare_and_coregister",
                    "MOD-04",
                    "compute",
                    wall_sec=250.0,
                    peak_rss_bytes=1_000_000_000,
                    status="COMPLETED",
                )
            ],
        ),
    )
    write_telemetry(
        s2,
        CostLedger(
            "r2",
            "h2",
            hardware_snapshot(s2),
            stages=[
                StageMetrics(
                    "filtering_unwrapping",
                    "MOD-05",
                    "compute",
                    wall_sec=750.0,
                    peak_rss_bytes=1_300_000_000,
                    status="COMPLETED",
                )
            ],
        ),
    )
    consolidate_stage_telemetry([s1, s2], merged, run_id="b0_test", config_hash="hash")

    out_json = tmp_path / "ph06_report.json"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(merged), "--out-json", str(out_json)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "dominant=filtering_unwrapping (75.0%, 750.0s)" in proc.stdout

    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["phase"] == "PH-06"
    assert report["dec12_gate_locked"] is False
    assert report["all_compute_stages_complete"] is True
    assert report["dominant_stage"] == "filtering_unwrapping"
    assert any(rec["lever"] == "multilook_looks" for rec in report["d3_lever_recommendations"])
