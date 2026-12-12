"""Tests for WS-D INT-1 through INT-4 integration checkpoints."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from dhara_drishti.integration import (
    check_repository_hygiene,
    inspect_workstream_availability,
    verify_int1_staging,
    verify_int2_baseline,
    verify_int3_sweeps_and_gates,
    verify_int4_multicity_and_release,
)
from dhara_drishti.mapping import HAS_MATPLOTLIB, HAS_PYPROJ, HAS_RASTERIO, CGWBWellObservation


def _make_manifest(city_id: str, crs_epsg: int, experiment_id: str = "B0") -> SimpleNamespace:
    h, w = 24, 24
    yy, xx = np.mgrid[0:h, 0:w]
    vel = (-20.0 * np.exp(-(((yy - 12) ** 2 + (xx - 12) ** 2) / 18.0))).astype(np.float32)
    std = np.full((h, w), 1.1, dtype=np.float32)
    coh = np.full((h, w), 0.82, dtype=np.float32)
    mask = np.ones((h, w), dtype=bool)
    mask[:2, :2] = False
    vel[:2, :2] = np.nan

    return SimpleNamespace(
        run_id=f"{city_id}_{experiment_id}_int",
        city_id=city_id,
        experiment_id=experiment_id,
        config_hash="0123456789abcdef",
        geometry="LOS",
        units="mm/yr",
        wavelength_m=0.05546576,
        epoch_dates=(date(2023, 1, 1), date(2024, 1, 1)),
        reference_rc=(2, 12),
        velocity_los_mmyr=vel,
        velocity_std_mmyr=std,
        temporal_coherence=coh,
        quality_mask=mask,
        displacement_los_mm=np.zeros((2, h, w), dtype=np.float32),
        crs_epsg=crs_epsg,
        bounds_utm=(690000.0, 3145000.0, 702000.0, 3157000.0),
        reference_latlon=(28.51, 77.06),
        metadata={"synthetic_fixture": True},
    )


def test_workstream_availability_and_int1(tmp_path: Path) -> None:
    avail = inspect_workstream_availability()
    assert avail["MOD-09"] is True

    rep1 = verify_int1_staging(work_dir=tmp_path)
    if avail["MOD-01"] and avail["MOD-02"] and avail["MOD-03"]:
        assert rep1.status == "PASSED", f"INT-1 failed: {rep1.checks_failed}"
    else:
        assert rep1.status == "BLOCKED"
        assert "MOD-01" in rep1.missing_modules


def test_mod02_cost_ledger_and_mod08_report_interop(tmp_path: Path) -> None:
    avail = inspect_workstream_availability()
    if not (avail["MOD-02"] and avail["MOD-08"]):
        return

    from dhara_drishti.evaluation.gate import CostSummary, PairedEvaluationResult
    from dhara_drishti.mapping import normalize_eval_record, render_cost_quality_figure
    from dhara_drishti.telemetry.profiler import CostLedger, profile_stage

    ledger = CostLedger(run_id="int_run_01", config_hash="0123456789abcdef")
    with profile_stage(
        "mapping_geotiff_export", tmp_path, ledger, module_id="MOD-09", kind="compute"
    ):
        pass
    assert any(
        s.stage_name == "mapping_geotiff_export" and s.module_id == "MOD-09" for s in ledger.stages
    )

    b0_eval = PairedEvaluationResult(
        run_id="r0",
        experiment_id="B0",
        city_id="delhi_ncr",
        config_hash="0123456789abcdef",
        baseline_ref_id="B0",
        is_baseline=True,
        status="COMPLETED",
        cache_state="cold",
        resampling_method="block_average",
        block_spacing_m=500.0,
        varied_parameters={},
        held_constant={},
        cost=CostSummary(download_time_sec=50.0, compute_wall_sec=300.0, peak_rss_gb=4.5),
        compute_time_delta_pct=0.0,
        peak_rss_delta_pct=0.0,
        valid_pixel_retention_pct=100.0,
        mask_diff_pct=0.0,
        bias_mmyr=0.0,
        rmse_mmyr=0.0,
        mae_mmyr=0.0,
        spatial_corr_block_pearson=1.0,
        spatial_corr_block_spearman=1.0,
        n_effective_blocks=16,
        hotspot_precision=1.0,
        hotspot_recall=1.0,
        hotspot_f1=1.0,
        delta_peak_hotspot_mmyr=0.0,
        median_vel_std_mmyr=1.1,
        median_temporal_coherence=0.82,
        stable_area_std_mmyr=1.0,
        b1_hotspot_overlap_status="PASS",
        asc_desc_consistency_r=None,
        cgwb_correlation_note="N/A",
        gnss_rmse_mmyr=None,
        gnss_mae_mmyr=None,
        validation_grade="C",
        grade_caveat="Grade C caveat",
        gate_verdict="BASELINE",
    )
    exp_eval = PairedEvaluationResult(
        run_id="r1",
        experiment_id="EXP-01",
        city_id="delhi_ncr",
        config_hash="fedcba9876543210",
        baseline_ref_id="B0",
        is_baseline=False,
        status="COMPLETED",
        cache_state="cold",
        resampling_method="block_average",
        block_spacing_m=500.0,
        varied_parameters={"redundant_k": 2},
        held_constant={},
        cost=CostSummary(download_time_sec=50.0, compute_wall_sec=140.0, peak_rss_gb=3.1),
        compute_time_delta_pct=-53.3,
        peak_rss_delta_pct=-31.1,
        valid_pixel_retention_pct=93.0,
        mask_diff_pct=7.0,
        bias_mmyr=-0.1,
        rmse_mmyr=1.2,
        mae_mmyr=0.9,
        spatial_corr_block_pearson=0.95,
        spatial_corr_block_spearman=0.94,
        n_effective_blocks=16,
        hotspot_precision=0.9,
        hotspot_recall=0.9,
        hotspot_f1=0.9,
        delta_peak_hotspot_mmyr=0.5,
        median_vel_std_mmyr=1.2,
        median_temporal_coherence=0.81,
        stable_area_std_mmyr=1.05,
        b1_hotspot_overlap_status="PASS",
        asc_desc_consistency_r=None,
        cgwb_correlation_note="N/A",
        gnss_rmse_mmyr=None,
        gnss_mae_mmyr=None,
        validation_grade="C",
        grade_caveat="Grade C caveat",
        gate_verdict="PASS",
    )
    norm_b0 = normalize_eval_record(b0_eval)
    norm_exp = normalize_eval_record(exp_eval)
    assert norm_b0.compute_wall_sec == 300.0
    assert norm_exp.rmse_mmyr == 1.2
    assert norm_exp.gate_verdict == "PASS"

    if HAS_MATPLOTLIB:
        fig = render_cost_quality_figure([b0_eval, exp_eval], tmp_path / "mod08_cost_quality.png")
        assert fig.exists() and fig.stat().st_size > 1000
        rep3 = verify_int3_sweeps_and_gates(
            eval_results=[b0_eval, exp_eval],
            figure_out_path=tmp_path / "int3_mod08.png",
        )
        assert rep3.status == "PASSED"


def test_int2_and_int3_contract_verification(tmp_path: Path) -> None:
    fake_run_result = SimpleNamespace(
        run_id="delhi_ncr_B0_int",
        city_id="delhi_ncr",
        experiment_id="B0",
        status="COMPLETED",
        deformation_manifest=_make_manifest("delhi_ncr", 32643),
    )
    rep2 = verify_int2_baseline(
        experiment_result=fake_run_result,
        out_dir=(tmp_path / "int2") if (HAS_RASTERIO and HAS_PYPROJ) else None,
    )
    assert rep2.status == "PASSED"
    if HAS_RASTERIO and HAS_PYPROJ:
        assert Path(rep2.details["velocity_geotiff"]).exists()

    if HAS_MATPLOTLIB:
        eval_results = [
            {
                "experiment_id": "B0",
                "city_id": "delhi_ncr",
                "cache_state": "cold",
                "gate_verdict": "BASELINE",
                "validation_grade": "C",
                "computational_cost": {
                    "compute_wall_sec": 400.0,
                    "download_time_sec": 90.0,
                    "peak_rss_gb": 6.0,
                },
                "output_quality_vs_b0": {
                    "rmse_mmyr": 0.0,
                    "bias_mmyr": 0.0,
                    "valid_pixel_retention_pct": 100.0,
                },
            },
            {
                "experiment_id": "EXP-01",
                "city_id": "delhi_ncr",
                "cache_state": "cold",
                "gate_verdict": "PASS",
                "validation_grade": "C",
                "computational_cost": {
                    "compute_wall_sec": 180.0,
                    "download_time_sec": 90.0,
                    "peak_rss_gb": 4.2,
                },
                "output_quality_vs_b0": {
                    "rmse_mmyr": 1.2,
                    "bias_mmyr": -0.1,
                    "valid_pixel_retention_pct": 94.0,
                },
            },
        ]
        rep3 = verify_int3_sweeps_and_gates(
            eval_results=eval_results,
            figure_out_path=tmp_path / "int3" / "cost_quality.png",
        )
        assert rep3.status == "PASSED"
        assert Path(rep3.details["figure_path"]).exists()

    # Unpaired candidate fails INT-3
    rep3_fail = verify_int3_sweeps_and_gates(
        eval_results=[
            {
                "experiment_id": "EXP-NOQUAL",
                "city_id": "delhi_ncr",
                "computational_cost": {"compute_wall_sec": 50.0},
            }
        ],
        figure_out_path=tmp_path / "int3_bad" / "bad.png",
    )
    assert rep3_fail.status == "FAILED"


def test_repo_hygiene_unconditional() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    passed, failed = check_repository_hygiene(repo_root)
    assert not failed, f"Repo hygiene failed: {failed}"
    assert "git_hygiene:zero_raw_binaries_or_secrets" in passed


@pytest.mark.skipif(
    not (HAS_RASTERIO and HAS_PYPROJ and HAS_MATPLOTLIB),
    reason="Requires optional [geo] + matplotlib packages not in minimal requirements-cpu.lock",
)
def test_int4_multicity_and_repo_hygiene(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    city_items = [
        {
            "product": _make_manifest("delhi_ncr", 32643),
            "validation_grade": "C",
            "rmse_mmyr": 0.0,
            "compute_ratio_vs_b0": 1.0,
            "stage_metrics": {"prep": 60.0, "unwrap": 200.0, "inv": 40.0},
        },
        {
            "product": _make_manifest("ahmedabad", 32643),
            "validation_grade": "C",
            "rmse_mmyr": 1.3,
            "compute_ratio_vs_b0": 0.48,
        },
        {
            "product": _make_manifest("kolkata", 32645),
            "validation_grade": "C",
            "rmse_mmyr": 1.9,
            "compute_ratio_vs_b0": 0.55,
        },
    ]
    wells = [
        CGWBWellObservation("W1", 28.48, 77.00, 1.1),
        CGWBWellObservation("W2", 28.49, 77.01, 0.7),
        CGWBWellObservation("W3", 28.45, 76.96, 0.1),
    ]
    report = verify_int4_multicity_and_release(
        repo_root=repo_root,
        city_items=city_items,
        out_dir=tmp_path / "int4",
        cgwb_wells=wells,
    )
    assert report.status == "PASSED", f"Failed checks: {report.checks_failed}"
    assert Path(report.details["multi_city_grid"]).exists()
    assert (tmp_path / "int4" / "int4_report.json").exists()
    saved = json.loads((tmp_path / "int4" / "int4_report.json").read_text(encoding="utf-8"))
    assert len(saved["details"]["cities"]) == 3


@pytest.mark.skipif(
    not (HAS_RASTERIO and HAS_PYPROJ and HAS_MATPLOTLIB),
    reason="Requires optional [geo] + matplotlib packages not in minimal requirements-cpu.lock",
)
def test_full_e2e_mod01_to_mod09_chain(tmp_path: Path) -> None:
    """Live INT-1..INT-4 end-to-end across WS-A, WS-B, WS-C, and WS-D (synthetic CPU SLCs)."""
    avail = inspect_workstream_availability()
    if not all(avail.values()):
        pytest.skip(f"Missing workstream modules: {[k for k, v in avail.items() if not v]}")

    from datetime import timedelta
    from hashlib import sha256

    from dhara_drishti.config import (
        CityConfig,
        PipelineConfig,
        RunConfig,
        SweepConfig,
        compute_config_hash,
    )
    from dhara_drishti.deformation import SENTINEL1_C_BAND_WAVELENGTH_M
    from dhara_drishti.evaluation import (
        GateConfig,
        evaluate_against_baseline,
        evaluate_baseline_reference,
    )
    from dhara_drishti.mapping import render_city_deformation_figure
    from dhara_drishti.orchestrator.runner import run_single_experiment
    from dhara_drishti.orchestrator.sweep import run_budget_sweep

    t0 = date(2024, 1, 1)
    epoch_dates = [t0 + timedelta(days=36 * i) for i in range(9)]
    yy, xx = np.mgrid[0:32, 0:32]
    vel_mmyr = -35.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2 * 5.0**2))
    vel_rel = vel_mmyr - vel_mmyr[0, 0]
    speckle = np.random.default_rng(77).uniform(-np.pi, np.pi, size=(32, 32))
    wavelength = SENTINEL1_C_BAND_WAVELENGTH_M

    slc_cube = np.stack(
        [
            np.exp(
                1j
                * (
                    speckle
                    - (4.0 * np.pi / wavelength) * ((vel_rel * ((d - t0).days / 365.25)) / 1000.0)
                )
            )
            for d in epoch_dates
        ],
        axis=0,
    ).astype(np.complex64)

    cube_path = tmp_path / "slc_cube.npy"
    np.save(cube_path, slc_cube)
    inputs_path = tmp_path / "inputs.json"
    inputs_path.write_text(
        json.dumps(
            {
                "mode": "synthetic",
                "product_type": "SYNTHETIC_SLC",
                "city_id": "del",
                "relative_orbit": 27,
                "direction": "ascending",
                "crs_epsg": 32643,
                "transform": [25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0],
                "epochs": [
                    {
                        "epoch_id": f"E{i:02d}",
                        "acquisition_date": d.isoformat(),
                        "perp_baseline_m": 0.0,
                    }
                    for i, d in enumerate(epoch_dates)
                ],
                "slc_cube_path": cube_path.name,
                "artifacts": [
                    {
                        "path": cube_path.name,
                        "sha256": sha256(cube_path.read_bytes()).hexdigest(),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    city = CityConfig(
        city_id="del",
        aoi_bounds=(77.00, 28.48, 77.13, 28.62),
        utm_epsg=32643,
        relative_orbit=27,
        direction="ascending",
        start_date=epoch_dates[0],
        end_date=epoch_dates[-1],
        reference_latlon=(28.55, 77.10),
        reference_rc=(0, 0),
    )
    pipeline = PipelineConfig(
        unwrapper="poisson_dct_synthetic",
        max_temporal_days=72,
        max_perp_baseline_m=150.0,
        network_strategy="dense_sbas",
        multilook_looks=(1, 1),
        pre_unwrap_coherence_min=0.4,
        coherence_window=(3, 3),
    )
    base_cfg = RunConfig(
        city=city,
        pipeline=pipeline,
        input_manifest=inputs_path,
        output_dir=tmp_path / "r",
    )
    base_cfg = RunConfig(
        city=base_cfg.city,
        pipeline=base_cfg.pipeline,
        input_manifest=base_cfg.input_manifest,
        output_dir=base_cfg.output_dir,
        experiment_id="B0",
        run_id="b0",
        config_hash=compute_config_hash(base_cfg),
    )

    b0_result = run_single_experiment(base_cfg, force_cold_cache=True)
    assert b0_result.status == "COMPLETED", b0_result.error_message

    rep2 = verify_int2_baseline(experiment_result=b0_result, out_dir=tmp_path / "int2_maps")
    assert rep2.status == "PASSED"
    assert Path(rep2.details["velocity_geotiff"]).exists()

    sweep_results = run_budget_sweep(
        base_cfg, SweepConfig(levers={"multilook_looks": [(2, 2)]}), force_cold_cache=True
    )
    assert len(sweep_results) == 1
    exp_result = sweep_results[0]
    assert exp_result.status == "COMPLETED", exp_result.error_message

    gate = GateConfig(
        status="LOCKED",
        min_coverage_pct=85.0,
        max_rmse_mmyr=5.0,
        max_abs_bias_mmyr=2.0,
        min_spatial_r=0.9,
        min_hotspot_f1=0.8,
        block_spacing_m=200.0,
        hotspot_threshold_mmyr=10.0,
    )
    b0_eval = evaluate_baseline_reference(b0_result, block_spacing_m=gate.block_spacing_m)
    exp_eval = evaluate_against_baseline(b0_result, exp_result, gate)
    assert exp_eval.gate_verdict == "PASS"

    rep3 = verify_int3_sweeps_and_gates(
        eval_results=[b0_eval, exp_eval],
        figure_out_path=tmp_path / "int3_pareto.png",
    )
    assert rep3.status == "PASSED"
    assert Path(rep3.details["figure_path"]).exists()

    city_fig = render_city_deformation_figure(
        b0_result.deformation_manifest,
        tmp_path / "b0_city_fig.png",
        city=city,
        stage_metrics=b0_result.cost_ledger.stage_wall_sec,
        evaluation_grade=b0_eval.validation_grade,
    )
    assert city_fig.exists() and city_fig.stat().st_size > 1000

    rep4 = verify_int4_multicity_and_release(
        repo_root=Path(__file__).resolve().parents[1],
        city_items=[
            {
                "product": b0_result.deformation_manifest,
                "city": city,
                "validation_grade": b0_eval.validation_grade,
                "rmse_mmyr": 0.0,
                "compute_ratio_vs_b0": 1.0,
                "stage_metrics": b0_result.cost_ledger.stage_wall_sec,
            },
            {
                "product": exp_result.deformation_manifest,
                "city": city,
                "validation_grade": exp_eval.validation_grade,
                "rmse_mmyr": exp_eval.rmse_mmyr,
                "compute_ratio_vs_b0": exp_result.cost_ledger.compute_wall_sec
                / max(b0_result.cost_ledger.compute_wall_sec, 1e-9),
            },
        ],
        out_dir=tmp_path / "int4_bundle",
        eval_results=[b0_eval, exp_eval],
    )
    assert rep4.status == "PASSED", rep4.checks_failed


def test_integration_cli_with_configs_and_eval_json(tmp_path: Path) -> None:
    import subprocess
    import sys

    repo_root = Path(__file__).resolve().parents[1]
    eval_path = tmp_path / "gate_verdict.json"
    eval_path.write_text(
        json.dumps(
            {
                "runs": [
                    {
                        "experiment_id": "B0",
                        "city_id": "delhi_ncr",
                        "cache_state": "cold",
                        "gate_verdict": "BASELINE",
                        "validation_grade": "B",
                        "computational_cost": {
                            "compute_wall_sec": 300.0,
                            "download_time_sec": 0.0,
                            "peak_rss_gb": 4.6,
                        },
                        "output_quality_vs_b0": {
                            "rmse_mmyr": 0.0,
                            "bias_mmyr": 0.0,
                            "valid_pixel_retention_pct": 100.0,
                        },
                    },
                    {
                        "experiment_id": "D3-002",
                        "city_id": "delhi_ncr",
                        "cache_state": "warm_coreg",
                        "gate_verdict": "FAIL",
                        "validation_grade": "B",
                        "computational_cost": {
                            "compute_wall_sec": 240.0,
                            "download_time_sec": 0.0,
                            "peak_rss_gb": 4.2,
                        },
                        "output_quality_vs_b0": {
                            "rmse_mmyr": 2.95,
                            "bias_mmyr": 0.06,
                            "valid_pixel_retention_pct": 99.9,
                        },
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "cli_out"
    cmd = [
        sys.executable,
        "-m",
        "dhara_drishti.integration",
        "--city-config",
        str(repo_root / "configs" / "cities" / "delhi_ncr.yaml"),
        "--experiment-config",
        str(repo_root / "configs" / "experiments" / "baseline_b0.yaml"),
    ]
    if HAS_MATPLOTLIB:
        cmd.extend(["--eval-json", str(eval_path), "--out-dir", str(out_dir)])
    else:
        cmd.extend(["--out-dir", str(out_dir)])

    proc = subprocess.run(cmd, cwd=repo_root, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    report = json.loads((out_dir / "integration_report.json").read_text(encoding="utf-8"))
    assert report["int1"]["status"] == "PASSED"
    assert "config_hash" in report["int1"]["details"]
    if HAS_MATPLOTLIB:
        assert report["int3"]["status"] == "PASSED"
        assert (out_dir / "int3_cost_quality.png").is_file()
