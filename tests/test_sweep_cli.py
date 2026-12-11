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


def test_run_sweep_cli_output_dir_and_experiment_filter(tmp_path: Path) -> None:
    custom_out = tmp_path / "custom_out"
    plan_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            str(REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml"),
            str(REPO_ROOT / "configs" / "sweeps" / "delhi_ncr_d3.yaml"),
            "--output-dir",
            str(custom_out),
            "--experiments",
            "D3-004",
            "--plan-only",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert plan_proc.returncode == 0, plan_proc.stderr
    expected_manifest = custom_out / "delhi_ncr" / "sweeps" / "d3_sweep_manifest.json"
    assert expected_manifest.is_file()
    payload = json.loads(expected_manifest.read_text(encoding="utf-8"))
    assert payload["n_experiments"] == 8

    bad_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            str(REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml"),
            str(REPO_ROOT / "configs" / "sweeps" / "delhi_ncr_d3.yaml"),
            "--experiments",
            "D3-999",
            "--plan-only",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_proc.returncode == 2
    assert "D3-999" in bad_proc.stderr


def test_run_budget_sweep_filter_resume_and_merge_manifest(tmp_path: Path) -> None:
    from types import SimpleNamespace

    from dhara_drishti.orchestrator.sweep import run_budget_sweep, write_sweep_manifest

    base = load_run_config(
        REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml",
        REPO_ROOT / "configs" / "experiments" / "baseline_b0.yaml",
    )
    from dataclasses import replace

    base = replace(base, output_dir=tmp_path)
    sweep = load_sweep_config(REPO_ROOT / "configs" / "sweeps" / "delhi_ncr_d3.yaml")
    planned = build_sweep_configs(base, sweep)

    calls: list[str] = []

    def fake_runner(cfg, force_cold_cache: bool = False):
        calls.append(cfg.experiment_id)
        work = (
            cfg.output_dir
            / cfg.city.city_id
            / cfg.experiment_id
            / cfg.config_hash[:12]
            / f"{cfg.city.city_id}_{cfg.experiment_id}"
        )
        work.mkdir(parents=True, exist_ok=True)
        summary_path = work / "run_summary.json"
        summary_path.write_text(
            json.dumps(
                {
                    "run_id": work.name,
                    "city_id": cfg.city.city_id,
                    "experiment_id": cfg.experiment_id,
                    "config_hash": cfg.config_hash,
                    "status": "COMPLETED",
                    "cache_state": "warm_coreg",
                }
            ),
            encoding="utf-8",
        )
        return SimpleNamespace(
            run_id=work.name,
            city_id=cfg.city.city_id,
            experiment_id=cfg.experiment_id,
            config_hash=cfg.config_hash,
            status="COMPLETED",
            cache_state="warm_coreg",
            run_summary_path=summary_path,
        )

    res1 = run_budget_sweep(base, sweep, runner=fake_runner, experiment_ids=["D3-004"])
    assert calls == ["D3-004"]
    assert len(res1) == 1
    manifest = write_sweep_manifest(planned, tmp_path / "m.json", results=res1, merge_existing=True)

    # Resume with D3-004 and D3-001 should skip D3-004 and execute D3-001 only.
    res2 = run_budget_sweep(
        base, sweep, runner=fake_runner, experiment_ids=["D3-001", "D3-004"], resume=True
    )
    assert calls == ["D3-004", "D3-001"]
    assert [r.experiment_id for r in res2] == ["D3-001", "D3-004"]
    write_sweep_manifest(planned, manifest, results=res2, merge_existing=True)
    saved = json.loads(manifest.read_text(encoding="utf-8"))
    status_by_id = {e["experiment_id"]: e["status"] for e in saved["experiments"]}
    assert status_by_id["D3-001"] == "COMPLETED"
    assert status_by_id["D3-004"] == "COMPLETED"
    assert status_by_id["D3-002"] == "PLANNED"
