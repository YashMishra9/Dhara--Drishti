"""Tests for DEL-06 cross-city transfer compiler (scripts/compile_ph08_transfer.py)."""

from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_map_bundle_cli import _create_mod06_output

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "compile_ph08_transfer.py"


def _make_city_eval(
    root: Path,
    city_id: str,
    b0_wall: float,
    cand_wall: float,
    rmse: float,
    verdict: str,
) -> Path:
    city_dir = root / f"eval_{city_id}"
    city_dir.mkdir(parents=True, exist_ok=True)
    failed = [] if verdict == "PASS" else ["hotspot_f1"]
    payload = {
        "gate_config": {"status": "LOCKED"},
        "runs": [
            {
                "experiment_id": "B0",
                "run_id": f"{city_id}_B0_run",
                "city_id": city_id,
                "config_hash": "a" * 64,
                "baseline_ref_id": "B0",
                "status": "COMPLETED",
                "validation_grade": "C",
                "cache_state": "cold",
                "varied_parameters": {},
                "computational_cost": {
                    "download_time_sec": 12.0,
                    "compute_wall_sec": b0_wall,
                    "compute_time_delta_pct_vs_b0": 0.0,
                    "peak_rss_gb": 4.5,
                },
                "output_quality_vs_b0": {
                    "valid_pixel_retention_pct": 100.0,
                    "bias_mmyr": 0.0,
                    "rmse_mmyr": 0.0,
                    "mae_mmyr": 0.0,
                },
                "independent_checks": {
                    "stable_area_std_mmyr": 3.8,
                    "b1_hotspot_overlap_status": "PASS",
                },
                "gate_verdict": "BASELINE",
                "failed_rules": [],
            },
            {
                "experiment_id": "D3-005",
                "run_id": f"{city_id}_D3_005_run",
                "city_id": city_id,
                "config_hash": "b" * 64,
                "baseline_ref_id": "B0",
                "status": "COMPLETED",
                "validation_grade": "C",
                "cache_state": "warm_coreg",
                "varied_parameters": {"network_strategy": "redundant_k"},
                "computational_cost": {
                    "download_time_sec": 0.0,
                    "compute_wall_sec": cand_wall,
                    "compute_time_delta_pct_vs_b0": round(
                        100.0 * (cand_wall - b0_wall) / b0_wall, 2
                    ),
                    "peak_rss_gb": 3.9,
                },
                "output_quality_vs_b0": {
                    "valid_pixel_retention_pct": 94.2,
                    "bias_mmyr": 0.4,
                    "rmse_mmyr": rmse,
                    "mae_mmyr": rmse * 0.75,
                    "spatial_corr_block_pearson": 0.94,
                    "hotspot_f1": 0.91 if verdict == "PASS" else 0.72,
                },
                "independent_checks": {
                    "stable_area_std_mmyr": 4.1,
                    "b1_hotspot_overlap_status": "PASS",
                },
                "gate_verdict": verdict,
                "failed_rules": failed,
            },
        ],
    }
    gv_path = city_dir / "gate_verdict.json"
    gv_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return city_dir


def test_compile_ph08_transfer_preserves_per_city_rows(tmp_path: Path) -> None:
    d_eval = _make_city_eval(tmp_path, "delhi_ncr", 1000.0, 620.0, 4.1, "PASS")
    a_eval = _make_city_eval(tmp_path, "ahmedabad", 900.0, 580.0, 4.5, "PASS")
    k_eval = _make_city_eval(tmp_path, "kolkata", 950.0, 610.0, 7.9, "FAIL")

    out_dir = tmp_path / "del06"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--city-eval",
            str(d_eval),
            "--city-eval",
            str(a_eval),
            "--city-eval",
            str(k_eval),
            "--gate-config",
            str(REPO_ROOT / "configs" / "gates" / "quality_gate.yaml"),
            "--out-dir",
            str(out_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    csv_path = out_dir / "transfer_matrix.csv"
    assert csv_path.is_file()
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 6
    assert [r["city_id"] for r in rows] == [
        "ahmedabad",
        "ahmedabad",
        "delhi_ncr",
        "delhi_ncr",
        "kolkata",
        "kolkata",
    ]
    assert all(r["city_id"] != "AVERAGE" for r in rows)

    summary = json.loads((out_dir / "transfer_summary.json").read_text(encoding="utf-8"))
    assert summary["no_cross_city_averaging"] is True
    assert summary["cities_evaluated"] == ["ahmedabad", "delhi_ncr", "kolkata"]
    xfer = summary["cross_city_experiment_transfer"]["D3-005"]
    assert xfer["cities_tested"] == 3
    assert xfer["cities_passed"] == 2
    assert xfer["transfers_cleanly"] is False
    assert (out_dir / "transfer_summary.md").is_file()


@pytest.mark.skipif(
    importlib.util.find_spec("matplotlib") is None,
    reason="Requires matplotlib for multi_city_comparison.png",
)
def test_compile_ph08_transfer_renders_multicity_grid(tmp_path: Path) -> None:
    d_eval = _make_city_eval(tmp_path, "delhi_ncr", 1000.0, 620.0, 4.1, "PASS")
    m_delhi = _create_mod06_output(tmp_path / "m_delhi")
    city_yaml = REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"
    out_dir = tmp_path / "del06_grid"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--city-eval",
            str(d_eval),
            "--city-manifest",
            str(m_delhi),
            str(city_yaml),
            "C",
            "--out-dir",
            str(out_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert (out_dir / "multi_city_comparison.png").is_file()
