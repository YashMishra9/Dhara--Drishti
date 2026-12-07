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
    with profile_stage("mapping_geotiff_export", tmp_path, ledger, module_id="MOD-09", kind="compute"):
        pass
    assert any(s.stage_name == "mapping_geotiff_export" and s.module_id == "MOD-09" for s in ledger.stages)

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
                "computational_cost": {"compute_wall_sec": 400.0, "download_time_sec": 90.0, "peak_rss_gb": 6.0},
                "output_quality_vs_b0": {"rmse_mmyr": 0.0, "bias_mmyr": 0.0, "valid_pixel_retention_pct": 100.0},
            },
            {
                "experiment_id": "EXP-01",
                "city_id": "delhi_ncr",
                "cache_state": "cold",
                "gate_verdict": "PASS",
                "validation_grade": "C",
                "computational_cost": {"compute_wall_sec": 180.0, "download_time_sec": 90.0, "peak_rss_gb": 4.2},
                "output_quality_vs_b0": {"rmse_mmyr": 1.2, "bias_mmyr": -0.1, "valid_pixel_retention_pct": 94.0},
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
        eval_results=[{"experiment_id": "EXP-NOQUAL", "city_id": "delhi_ncr", "computational_cost": {"compute_wall_sec": 50.0}}],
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

