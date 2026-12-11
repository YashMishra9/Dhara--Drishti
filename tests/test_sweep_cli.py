"""Unit tests for MOD-07 D3 sweep config and scripts/run_sweep.py CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from dhara_drishti.config import load_run_config, load_sweep_config
from dhara_drishti.orchestrator.sweep import build_sweep_configs

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "run_sweep.py"


def test_delhi_d3_sweep_yaml_expands_cleanly_from_baseline() -> None:
    base = load_run_config(
        REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml",
        REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml",
    )
    sweep = load_sweep_config(REPO_ROOT / "configs" / "sweeps" / "delhi_ncr_d3.yaml")
    variants = build_sweep_configs(base, sweep)
    assert len(variants) == 8
    assert [v.experiment_id for v in variants] == [f"D3-{i:03d}" for i in range(1, 9)]
    assert len({v.config_hash for v in variants}) == 8
    # Baseline invariants stay locked across all variants.
    for variant in variants:
        assert variant.city == base.city
        assert variant.input_manifest == base.input_manifest


def test_run_sweep_cli_plan_only_and_gate_guard(tmp_path: Path) -> None:
    manifest_out = tmp_path / "sweep_manifest.json"
    plan_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            str(REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml"),
            str(REPO_ROOT / "configs" / "sweeps" / "delhi_ncr_d3.yaml"),
            "--plan-only",
            "--manifest-out",
            str(manifest_out),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert plan_proc.returncode == 0, plan_proc.stderr
    assert manifest_out.is_file()
    payload = json.loads(manifest_out.read_text(encoding="utf-8"))
    assert payload["n_experiments"] == 8
    assert all(exp["status"] == "PLANNED" for exp in payload["experiments"])

    # Live execution refuses to run when supplied an unlocked gate (DEC-12), while repo gate is LOCKED.
    unlocked_gate = tmp_path / "unlocked_gate.yaml"
    unlocked_gate.write_text("status: TO_BE_DEFINED_AFTER_BASELINE\n", encoding="utf-8")
    blocked_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            str(REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml"),
            str(REPO_ROOT / "configs" / "sweeps" / "delhi_ncr_d3.yaml"),
            "--gate",
            str(unlocked_gate),
            "--manifest-out",
            str(tmp_path / "blocked.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert blocked_proc.returncode == 2
    assert "TO_BE_DEFINED_AFTER_BASELINE" in blocked_proc.stderr
