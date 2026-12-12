"""Unit tests for PH-07 scaling curve compiler CLI (scripts/compile_ph07_scaling.py)."""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "compile_ph07_scaling.py"


def _write_fake_run(
    run_dir: Path,
    *,
    run_id: str,
    config_hash: str,
    cache_state: str,
    compute_wall_sec: float,
    cpu_sec: float,
    peak_rss_gb: float,
) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run_summary.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "config_hash": config_hash,
                "status": "COMPLETED",
                "cache_state": cache_state,
            }
        ),
        encoding="utf-8",
    )
    with (run_dir / "cost_ledger.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "run_id",
                "config_hash",
                "cache_state",
                "download_time_sec",
                "compute_wall_sec",
                "peak_rss_gb",
                "peak_scratch_gb",
                "retained_output_gb",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "run_id": run_id,
                "config_hash": config_hash,
                "cache_state": cache_state,
                "download_time_sec": 0.0,
                "compute_wall_sec": compute_wall_sec,
                "peak_rss_gb": peak_rss_gb,
                "peak_scratch_gb": 1.25,
                "retained_output_gb": 0.02,
            }
        )
    (run_dir / "stage_metrics.json").write_text(
        json.dumps(
            [
                {"stage_name": "unwrap", "kind": "compute", "cpu_sec": cpu_sec},
                {"stage_name": "detail_sub", "kind": "detail", "cpu_sec": 999.0},
            ]
        ),
        encoding="utf-8",
    )
    return run_dir


def test_compile_ph07_scaling_cli_outputs_fit_and_separates_cold(tmp_path: Path) -> None:
    plan_dir = tmp_path / "plan"
    plan_dir.mkdir()
    plan_path = plan_dir / "scaling_plan.json"
    runs_meta = [
        {"n_epochs": 15, "n_pairs": 50, "config_hash": "aaaa1111bbbb2222"},
        {"n_epochs": 30, "n_pairs": 110, "config_hash": "cccc3333dddd4444"},
        {"n_epochs": 61, "n_pairs": 230, "config_hash": "eeee5555ffff6666"},
    ]
    plan_path.write_text(
        json.dumps({"schema_version": "1.0", "city_id": "delhi_ncr", "scaling_runs": runs_meta}),
        encoding="utf-8",
    )

    runs_root = tmp_path / "runs"
    _write_fake_run(
        runs_root / "n15" / "aaaa1111bbbb",
        run_id="r15",
        config_hash="aaaa1111bbbb2222",
        cache_state="warm_coreg",
        compute_wall_sec=100.0,
        cpu_sec=220.0,
        peak_rss_gb=2.1,
    )
    _write_fake_run(
        runs_root / "n30" / "cccc3333dddd",
        run_id="r30",
        config_hash="cccc3333dddd4444",
        cache_state="warm_coreg",
        compute_wall_sec=250.0,
        cpu_sec=560.0,
        peak_rss_gb=3.0,
    )
    b0_warm = _write_fake_run(
        tmp_path / "b0_warm",
        run_id="r61w",
        config_hash="eeee5555ffff6666",
        cache_state="warm_coreg",
        compute_wall_sec=600.0,
        cpu_sec=1400.0,
        peak_rss_gb=4.6,
    )
    b0_cold = _write_fake_run(
        tmp_path / "b0_cold",
        run_id="r61c",
        config_hash="eeee5555ffff6666",
        cache_state="cold",
        compute_wall_sec=1100.0,
        cpu_sec=2500.0,
        peak_rss_gb=4.7,
    )

    out_dir = tmp_path / "del05_out"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(plan_path),
            str(out_dir),
            "--runs-root",
            str(runs_root),
            "--baseline-warm-dir",
            str(b0_warm),
            "--baseline-cold-dir",
            str(b0_cold),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    summary = json.loads((out_dir / "scaling_curve_summary.json").read_text(encoding="utf-8"))
    assert len(summary["points"]) == 4
    assert summary["points"][0]["compute_cpu_sec"] == 220.0  # detail rows excluded
    fit = summary["scaling_fit"]
    assert fit["n_points"] == 3
    assert fit["postcoreg_power_law_vs_epochs"]["exponent"] > 1.0
    assert (out_dir / "scaling_curve.csv").is_file()


def test_compile_ph07_scaling_fails_loudly_on_missing_point(tmp_path: Path) -> None:
    plan_path = tmp_path / "scaling_plan.json"
    plan_path.write_text(
        json.dumps(
            {
                "city_id": "delhi_ncr",
                "scaling_runs": [{"n_epochs": 15, "n_pairs": 50, "config_hash": "missing123456"}],
            }
        ),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(plan_path), str(tmp_path / "out")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
