"""Unit and synthetic integration tests for MOD-08 (`dhara_drishti.evaluation`).

All inputs in this module are clearly labeled SYNTHETIC TEST FIXTURES running on pure CPU.
Compatible with both `pytest` and `python -m unittest`.
"""

from __future__ import annotations

import csv
import json
import math
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import yaml

from dhara_drishti.evaluation import (
    GRADE_A_CAVEAT,
    GRADE_B_CAVEAT,
    GRADE_C_CAVEAT,
    CostSummary,
    EvaluationContractError,
    GateConfig,
    GateConfigError,
    PairedEvaluationResult,
    PublishedHotspotZone,
    RasterGrid,
    align_baseline_and_candidate,
    block_average_to_target,
    calibrate_gate_from_baseline,
    check_asc_desc_consistency,
    check_b1_hotspots,
    check_cgwb_correlation,
    check_gnss_agreement,
    compute_baseline_signal_stats,
    compute_bulk_metrics,
    compute_hotspot_metrics,
    compute_spatial_block_metrics,
    compute_stable_area_noise,
    evaluate_against_baseline,
    evaluate_sweep_batch,
    export_evaluation_report,
    grid_from_manifest,
    identify_pareto_frontier,
    load_gate_config,
    parse_unr_tenv3,
    project_enu_to_los,
    validate_paired_reporting,
)


def _make_synthetic_bowl_grid(
    rows: int = 24,
    cols: int = 24,
    pixel_m: float = 40.0,
    peak_mmyr: float = -45.0,
    sigma_px: float = 2.5,
    noise_std: float = 0.4,
    seed: int = 42,
    crs_epsg: int = 32643,
    origin_xy: tuple[float, float] = (700000.0, 3160000.0),
) -> tuple[np.ndarray, np.ndarray, tuple[float, float, float, float, float, float]]:
    """Create a deterministic SYNTHETIC TEST FIXTURE Gaussian subsidence bowl on UTM grid."""
    rng = np.random.default_rng(seed)
    rr, cc = np.indices((rows, cols), dtype=np.float64)
    center_r = rows / 2.0 - 0.5
    center_c = cols / 2.0 - 0.5
    r2 = (rr - center_r) ** 2 + (cc - center_c) ** 2
    signal = peak_mmyr * np.exp(-r2 / (2.0 * sigma_px**2))
    noise = rng.normal(0.0, noise_std, size=(rows, cols))
    vel = signal + noise
    mask = np.ones((rows, cols), dtype=bool)
    transform = (pixel_m, 0.0, origin_xy[0], 0.0, -pixel_m, origin_xy[1])
    return vel, mask, transform


def _make_synthetic_run(
    *,
    run_id: str,
    experiment_id: str,
    city_id: str,
    vel: np.ndarray,
    mask: np.ndarray,
    transform: tuple[float, float, float, float, float, float],
    compute_wall_sec: float,
    download_time_sec: float = 12.0,
    peak_rss_gb: float = 4.0,
    peak_scratch_gb: float = 6.0,
    crs_epsg: int = 32643,
    status: str = "COMPLETED",
    cache_state: str = "cold",
    varied_parameters: dict | None = None,
    held_constant: dict | None = None,
) -> SimpleNamespace:
    """Create a SYNTHETIC TEST FIXTURE ExperimentRunResult matching WS-A/WS-B contracts."""
    std_err = np.where(mask, 0.8, np.nan).astype(np.float32)
    coh = np.where(mask, 0.82, 0.1).astype(np.float32)
    manifest = (
        SimpleNamespace(
            run_id=run_id,
            city_id=city_id,
            experiment_id=experiment_id,
            config_hash=f"hash_{experiment_id}",
            geometry="LOS",
            units="mm/yr",
            wavelength_m=0.055465763,
            epoch_dates=(date(2023, 1, 1), date(2024, 1, 1)),
            reference_rc=(0, 0),
            velocity_los_mmyr=np.where(mask, vel, np.nan).astype(np.float32),
            velocity_std_mmyr=std_err,
            temporal_coherence=coh,
            quality_mask=mask,
            crs_epsg=crs_epsg,
            transform=transform,
            artifact_paths={},
            metadata={"synthetic": True},
        )
        if status == "COMPLETED"
        else None
    )
    ledger = SimpleNamespace(
        download_time_sec=download_time_sec,
        compute_wall_sec=compute_wall_sec,
        stage_wall_sec={"acquisition": download_time_sec, "inversion_velocity": compute_wall_sec},
        peak_rss_gb=peak_rss_gb,
        raw_download_gb=0.4,
        peak_scratch_gb=peak_scratch_gb,
        retained_output_gb=0.05,
        cloud_credits_or_cost=0.0,
        hardware_snapshot={"cpu_model": "SyntheticCPU", "cores_logical": 8, "ram_gb": 16},
    )
    return SimpleNamespace(
        run_id=run_id,
        experiment_id=experiment_id,
        city_id=city_id,
        config_hash=f"hash_{experiment_id}",
        status=status,
        cache_state=cache_state,
        cost_ledger=ledger,
        deformation_manifest=manifest,
        varied_parameters=varied_parameters or {},
        held_constant=held_constant
        or {
            "track": "T100",
            "date_range": ["2023-01-01", "2024-01-01"],
            "reference_point_latlon": [28.6, 77.1],
        },
        failed_stage="unwrap" if status == "FAILED" else None,
        error_message="Synthetic unwrapper failure" if status == "FAILED" else None,
    )


class TestGridAlignmentAndMasking(unittest.TestCase):
    def test_rejects_missing_or_non_utm_crs_and_missing_transform(self) -> None:
        vel = np.zeros((4, 4), dtype=np.float64)
        mask = np.ones((4, 4), dtype=bool)
        with self.assertRaises(EvaluationContractError):
            RasterGrid(vel, mask, crs_epsg=4326, transform=(40.0, 0.0, 0.0, 0.0, -40.0, 160.0))

        bad_manifest = SimpleNamespace(
            geometry="LOS",
            units="mm/yr",
            velocity_los_mmyr=vel,
            quality_mask=mask,
            crs_epsg=None,
            transform=(40.0, 0.0, 0.0, 0.0, -40.0, 160.0),
        )
        with self.assertRaises(EvaluationContractError):
            grid_from_manifest(bad_manifest)

        no_transform_manifest = SimpleNamespace(
            geometry="LOS",
            units="mm/yr",
            velocity_los_mmyr=vel,
            quality_mask=mask,
            crs_epsg=32643,
            transform=None,
        )
        with self.assertRaises(EvaluationContractError):
            grid_from_manifest(no_transform_manifest)

    def test_block_average_enforces_50_percent_valid_rule_and_no_zero_fill(self) -> None:
        # 4x4 fine grid at 40m -> 2x2 coarse grid at 80m
        fine_vals = np.array(
            [
                [10.0, 20.0, -40.0, np.nan],
                [30.0, 40.0, np.nan, np.nan],
                [-10.0, -30.0, 5.0, 15.0],
                [np.nan, np.nan, 25.0, 35.0],
            ],
            dtype=np.float64,
        )
        fine_mask = np.isfinite(fine_vals)
        src_tf = (40.0, 0.0, 700000.0, 0.0, -40.0, 3160000.0)
        dst_tf = (80.0, 0.0, 700000.0, 0.0, -80.0, 3160000.0)

        out_vals, out_mask = block_average_to_target(
            fine_vals, fine_mask, src_tf, (2, 2), dst_tf, min_valid_fraction=0.5
        )
        # (0,0): 4/4 valid -> mean 25.0
        self.assertTrue(out_mask[0, 0])
        self.assertAlmostEqual(out_vals[0, 0], 25.0, places=6)
        # (0,1): 1/4 valid (<50%) -> masked NaN, never zero-filled
        self.assertFalse(out_mask[0, 1])
        self.assertTrue(math.isnan(out_vals[0, 1]))
        # (1,0): 2/4 valid (==50%) -> mean -20.0
        self.assertTrue(out_mask[1, 0])
        self.assertAlmostEqual(out_vals[1, 0], -20.0, places=6)
        # (1,1): 4/4 valid -> mean 20.0
        self.assertTrue(out_mask[1, 1])
        self.assertAlmostEqual(out_vals[1, 1], 20.0, places=6)

    def test_dual_scale_alignment_intersection_mask_and_coverage(self) -> None:
        b0_vel, b0_mask, b0_tf = _make_synthetic_bowl_grid(
            rows=16, cols=16, pixel_m=40.0, noise_std=0.0
        )
        # Coarser 8x8 candidate at 80m, masking out 2 of 64 cells
        exp_vel_80, exp_mask_80, exp_tf = _make_synthetic_bowl_grid(
            rows=8, cols=8, pixel_m=80.0, noise_std=0.0
        )
        exp_mask_80[0, 0] = False
        exp_mask_80[0, 1] = False

        b0_grid = RasterGrid(b0_vel, b0_mask, crs_epsg=32643, transform=b0_tf)
        exp_grid = RasterGrid(exp_vel_80, exp_mask_80, crs_epsg=32643, transform=exp_tf)

        aligned = align_baseline_and_candidate(b0_grid, exp_grid)
        self.assertEqual(aligned.resampling_method, "block_average")
        self.assertEqual(aligned.bulk_shape, (8, 8))
        self.assertEqual(aligned.b0_valid_count, 64)
        self.assertEqual(aligned.exp_valid_count, 62)
        self.assertEqual(aligned.common_valid_count, 62)
        self.assertAlmostEqual(aligned.valid_pixel_retention_pct, 100.0 * 62 / 64, places=5)
        self.assertAlmostEqual(aligned.mask_diff_pct, 100.0 * 2 / 64, places=5)
        # Fine grid retains original 16x16 shape for Delta_Hotspot
        self.assertEqual(aligned.b0_fine.shape, (16, 16))
        self.assertEqual(aligned.exp_upsampled_fine.shape, (16, 16))

    def test_empty_common_mask_raises_contract_error(self) -> None:
        vel = np.ones((8, 8), dtype=np.float64)
        tf = (40.0, 0.0, 700000.0, 0.0, -40.0, 3160000.0)
        m1 = np.zeros((8, 8), dtype=bool)
        m1[:4, :] = True
        m2 = np.zeros((8, 8), dtype=bool)
        m2[4:, :] = True
        g1 = RasterGrid(vel, m1, crs_epsg=32643, transform=tf)
        g2 = RasterGrid(vel, m2, crs_epsg=32643, transform=tf)
        with self.assertRaises(EvaluationContractError):
            align_baseline_and_candidate(g1, g2)


class TestMetricsAndHotspotFidelity(unittest.TestCase):
    def test_bulk_block_and_delta_hotspot_metrics(self) -> None:
        # Fine 40m baseline with sharp -60 mm/yr cone (sigma=1.5 px = 60m)
        b0_vel, b0_mask, b0_tf = _make_synthetic_bowl_grid(
            rows=32, cols=32, pixel_m=40.0, peak_mmyr=-60.0, sigma_px=1.5, noise_std=0.0
        )
        # Coarse 80m candidate created by block-averaging B0 -> blurs peak!
        exp_tf = (80.0, 0.0, 700000.0, 0.0, -80.0, 3160000.0)
        exp_vel, exp_mask = block_average_to_target(b0_vel, b0_mask, b0_tf, (16, 16), exp_tf)

        b0_grid = RasterGrid(b0_vel, b0_mask, crs_epsg=32643, transform=b0_tf)
        exp_grid = RasterGrid(exp_vel, exp_mask, crs_epsg=32643, transform=exp_tf)
        aligned = align_baseline_and_candidate(b0_grid, exp_grid)

        bulk = compute_bulk_metrics(aligned)
        # Because B0 was block-averaged identically onto EXP grid, bulk RMSE/bias ~ 0
        self.assertAlmostEqual(bulk.rmse_mmyr, 0.0, places=6)
        self.assertAlmostEqual(bulk.bias_mmyr, 0.0, places=6)

        block = compute_spatial_block_metrics(aligned, block_spacing_m=320.0)
        self.assertEqual(block.n_effective_blocks, 16)
        self.assertAlmostEqual(block.pearson_r or 0.0, 1.0, places=5)
        self.assertAlmostEqual(block.spearman_rho or 0.0, 1.0, places=5)

        # Un-coarsened fine-grid Delta_Hotspot catches the peak dilution!
        hotspot = compute_hotspot_metrics(aligned, hotspot_threshold_mmyr=10.0)
        self.assertIsNotNone(hotspot.delta_peak_hotspot_mmyr)
        self.assertLess(hotspot.delta_peak_hotspot_mmyr or 0.0, -5.0)
        self.assertGreater(hotspot.f1 or 0.0, 0.8)


class TestIndependentChecksAndValidationGrades(unittest.TestCase):
    def test_unr_tenv3_parse_and_los_projection_grade_a(self) -> None:
        # Synthetic UNR .tenv3 with pure subsidence vu = -20 mm/yr, ve = 5 mm/yr, vn = 0 mm/yr
        lines = [
            "site YYMMMDD yyyy.yyyy _MJD week d reflon _e0(m) __east(m) ____n0(m) _north(m) u0(m) __up(m) _ant(m) sig_e(m) sig_n(m) sig_u(m)"
        ]
        for idx, yr in enumerate([2022.0, 2022.5, 2023.0, 2023.5, 2024.0]):
            dt = yr - 2022.0
            e_m = 0.005 * dt
            n_m = 0.0
            u_m = -0.020 * dt
            lines.append(
                f"DELH 22JAN0{idx + 1} {yr:.4f} 59580 2191 0 77.1 0 {e_m:.6f} 0 {n_m:.6f} 0 {u_m:.6f} 0 0.001 0.001 0.002"
            )
        tenv3_text = "\n".join(lines)
        est = parse_unr_tenv3(tenv3_text, start_date=date(2022, 1, 1), end_date=date(2024, 12, 31))
        self.assertEqual(est.station_id, "DELH")
        self.assertAlmostEqual(est.ve_mmyr, 5.0, places=3)
        self.assertAlmostEqual(est.vu_mmyr, -20.0, places=3)

        inc_deg = 39.0
        hdg_deg = -13.0
        expected_los = project_enu_to_los(
            5.0, 0.0, -20.0, incidence_deg=inc_deg, heading_deg=hdg_deg
        )
        # Positive uplift -> positive LOS; here subsidence dominates so expected_los < 0
        self.assertLess(expected_los, -15.0)

        tf = (40.0, 0.0, 700000.0, 0.0, -40.0, 3160000.0)
        vel = np.full((10, 10), expected_los, dtype=np.float64)
        mask = np.ones((10, 10), dtype=bool)
        grid = RasterGrid(vel, mask, crs_epsg=32643, transform=tf)

        gnss_cmp = check_gnss_agreement(
            grid,
            [est],
            {"DELH": (700200.0, 3159800.0)},
            incidence_deg=inc_deg,
            heading_deg=hdg_deg,
            buffer_radius_m=100.0,
        )
        self.assertEqual(gnss_cmp.n_stations, 1)
        self.assertIsNotNone(gnss_cmp.gnss_rmse_mmyr)
        assert gnss_cmp.gnss_rmse_mmyr is not None
        self.assertAlmostEqual(gnss_cmp.gnss_rmse_mmyr, 0.0, places=4)
        self.assertIn("point-to-pixel", gnss_cmp.caveat)

    def test_b1_sanity_cgwb_asc_desc_and_grades_b_c(self) -> None:
        vel, mask, tf = _make_synthetic_bowl_grid(
            rows=20, cols=20, pixel_m=40.0, peak_mmyr=-40.0, noise_std=0.2
        )
        grid = RasterGrid(vel, mask, crs_epsg=32643, transform=tf)
        zone = PublishedHotspotZone(
            name="Kapashera_Synthetic",
            expected_sign="negative",
            min_abs_rate_mmyr=25.0,
            max_abs_rate_mmyr=60.0,
            citation="Garg et al. (2022) [SYNTHETIC TEST]",
            utm_bbox=(700240.0, 3159440.0, 700560.0, 3159760.0),
        )
        b1 = check_b1_hotspots(grid, [zone])
        self.assertEqual(b1.status, "PASS")

        # Wrong sign zone should FAIL
        bad_zone = PublishedHotspotZone(
            name="Inverted_Zone",
            expected_sign="positive",
            min_abs_rate_mmyr=25.0,
            max_abs_rate_mmyr=60.0,
            citation="Synthetic",
            utm_bbox=(700240.0, 3159440.0, 700560.0, 3159760.0),
        )
        self.assertEqual(check_b1_hotspots(grid, [bad_zone]).status, "FAIL")

        # Stable area & Grade C caveat
        stable_mask = np.zeros_like(mask)
        stable_mask[:4, :4] = True
        stable_rep = compute_stable_area_noise(vel, mask, stable_mask)
        self.assertLess(stable_rep.stable_area_std_mmyr, 1.0)

        # Grade B via asc/desc + CGWB
        partner = RasterGrid(vel * 0.92, mask, crs_epsg=32643, transform=tf)
        asc_desc = check_asc_desc_consistency(grid, partner)
        self.assertGreater(asc_desc.asc_desc_consistency_r or 0.0, 0.99)

        cgwb = check_cgwb_correlation(
            grid,
            {"W1": (700400.0, 3159600.0), "W2": (700320.0, 3159600.0), "W3": (700120.0, 3159880.0)},
            {"W1": 1.8, "W2": 1.2, "W3": 0.1},
            buffer_radius_m=80.0,
        )
        self.assertEqual(cgwb.n_wells, 3)
        self.assertLess(cgwb.pearson_r or 0.0, -0.8)

        # Grade C text matches EVALUATION_PROTOCOL verbatim
        self.assertIn("not absolute accuracy", GRADE_C_CAVEAT)
        self.assertIn("Grade B", GRADE_B_CAVEAT)
        self.assertIn("Grade A", GRADE_A_CAVEAT)


class TestQualityGateAndReporting(unittest.TestCase):
    def test_unlocked_gate_raises_and_ph06_calibration_works(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gate_path = Path(tmp) / "quality_gate.yaml"
            gate_path.write_text(
                yaml.safe_dump(
                    {
                        "status": "TO_BE_DEFINED_AFTER_BASELINE",
                        "min_coverage_pct": "TO_BE_DEFINED_AFTER_BASELINE",
                        "max_rmse_mmyr": "TO_BE_DEFINED_AFTER_BASELINE",
                        "max_abs_bias_mmyr": "TO_BE_DEFINED_AFTER_BASELINE",
                        "min_spatial_r": "TO_BE_DEFINED_AFTER_BASELINE",
                        "min_hotspot_f1": "TO_BE_DEFINED_AFTER_BASELINE",
                    }
                ),
                encoding="utf-8",
            )
            uncalibrated = load_gate_config(gate_path)
            self.assertEqual(uncalibrated.status, "TO_BE_DEFINED_AFTER_BASELINE")

            vel, mask, tf = _make_synthetic_bowl_grid(
                rows=24, cols=24, pixel_m=40.0, peak_mmyr=-40.0, noise_std=0.5
            )
            stable_mask = np.zeros_like(mask)
            stable_mask[:5, :5] = True
            b0_grid = RasterGrid(
                vel, mask, std_err=np.full_like(vel, 0.8), crs_epsg=32643, transform=tf
            )
            stats = compute_baseline_signal_stats(b0_grid, stable_mask)
            locked_gate = calibrate_gate_from_baseline(stats, block_spacing_m=160.0)
            self.assertEqual(locked_gate.status, "LOCKED")

            b0_run = _make_synthetic_run(
                run_id="r0",
                experiment_id="B0",
                city_id="delhi_ncr",
                vel=vel,
                mask=mask,
                transform=tf,
                compute_wall_sec=100.0,
            )
            cand_run = _make_synthetic_run(
                run_id="r1",
                experiment_id="EXP-A",
                city_id="delhi_ncr",
                vel=vel + 0.05,
                mask=mask,
                transform=tf,
                compute_wall_sec=40.0,
                varied_parameters={"network_strategy": "redundant_k"},
            )
            with self.assertRaises(GateConfigError):
                evaluate_against_baseline(b0_run, cand_run, uncalibrated)

            res = evaluate_against_baseline(
                b0_run,
                cand_run,
                locked_gate,
                stable_mask_b0=stable_mask,
                stable_mask_cand=stable_mask,
            )
            self.assertEqual(res.gate_verdict, "PASS")
            self.assertAlmostEqual(res.compute_time_delta_pct or 0.0, -60.0, places=4)

    def test_gate_pass_fail_pareto_and_report_exports(self) -> None:
        vel, mask, tf = _make_synthetic_bowl_grid(
            rows=24, cols=24, pixel_m=40.0, peak_mmyr=-45.0, noise_std=0.3
        )
        stable_mask = np.zeros_like(mask)
        stable_mask[:5, :5] = True

        gate = GateConfig(
            status="LOCKED",
            min_coverage_pct=85.0,
            max_rmse_mmyr=3.0,
            max_abs_bias_mmyr=1.0,
            min_spatial_r=0.90,
            min_hotspot_f1=0.85,
            max_stable_std_ratio=1.5,
            block_spacing_m=160.0,
            hotspot_threshold_mmyr=10.0,
        )

        b0_run = _make_synthetic_run(
            run_id="r_b0",
            experiment_id="B0",
            city_id="delhi_ncr",
            vel=vel,
            mask=mask,
            transform=tf,
            compute_wall_sec=200.0,
            peak_rss_gb=8.0,
        )
        # EXP-A: faster (80s), small error -> PASS
        exp_a = _make_synthetic_run(
            run_id="r_a",
            experiment_id="EXP-A",
            city_id="delhi_ncr",
            vel=vel - 0.2,
            mask=mask,
            transform=tf,
            compute_wall_sec=80.0,
            peak_rss_gb=5.0,
            cache_state="warm_coreg",
            varied_parameters={"network_strategy": "redundant_k"},
        )
        # EXP-B: fastest (30s) but large RMSE & bias -> FAIL
        exp_b = _make_synthetic_run(
            run_id="r_b",
            experiment_id="EXP-B",
            city_id="delhi_ncr",
            vel=vel * 0.4 + 4.0,
            mask=mask,
            transform=tf,
            compute_wall_sec=30.0,
            peak_rss_gb=3.0,
            varied_parameters={"multilook_looks": "8x2"},
        )
        # EXP-C: dominated by EXP-A (slower 120s and worse error than EXP-A)
        exp_c = _make_synthetic_run(
            run_id="r_c",
            experiment_id="EXP-C",
            city_id="delhi_ncr",
            vel=vel + 0.8,
            mask=mask,
            transform=tf,
            compute_wall_sec=120.0,
            peak_rss_gb=6.0,
            varied_parameters={"pre_unwrap_coherence_min": 0.45},
        )
        # EXP-FAIL: pipeline execution failed
        exp_failed = _make_synthetic_run(
            run_id="r_fail",
            experiment_id="EXP-FAIL",
            city_id="delhi_ncr",
            vel=vel,
            mask=mask,
            transform=tf,
            compute_wall_sec=10.0,
            status="FAILED",
        )

        with tempfile.TemporaryDirectory() as tmp:
            report = evaluate_sweep_batch(
                b0_run,
                [exp_a, exp_b, exp_c, exp_failed],
                gate,
                tmp,
                stable_mask_b0=stable_mask,
                stable_mask_cand=stable_mask,
            )
            verdicts = {r.experiment_id: r.gate_verdict for r in report.results}
            self.assertEqual(verdicts["B0"], "BASELINE")
            self.assertEqual(verdicts["EXP-A"], "PASS")
            self.assertEqual(verdicts["EXP-B"], "FAIL")
            self.assertEqual(verdicts["EXP-FAIL"], "FAIL")

            # Pareto frontier has EXP-B (30s, high RMSE) and EXP-A (80s, low RMSE); EXP-C is dominated
            self.assertIn("EXP-A", report.pareto.pareto_experiment_ids)
            self.assertIn("EXP-B", report.pareto.pareto_experiment_ids)
            self.assertIn("EXP-C", report.pareto.dominated_experiment_ids)
            self.assertEqual(report.pareto.selected_experiment_id, "EXP-A")

            # Verify CSV, JSON, YAML files exist and hold paired cost+quality
            self.assertTrue(report.comparison_table_path.exists())
            self.assertTrue(report.gate_verdict_path.exists())
            self.assertTrue(report.transfer_matrix_path.exists())
            with report.comparison_table_path.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 5)
            verdict_json = json.loads(report.gate_verdict_path.read_text(encoding="utf-8"))
            self.assertEqual(verdict_json["pareto"]["selected_experiment_id"], "EXP-A")

    def test_rejects_unpaired_cost_reporting_and_invariant_mismatch(self) -> None:
        vel, mask, tf = _make_synthetic_bowl_grid(rows=16, cols=16, pixel_m=40.0)
        gate = GateConfig(
            status="LOCKED",
            min_coverage_pct=85.0,
            max_rmse_mmyr=3.0,
            max_abs_bias_mmyr=1.0,
            min_spatial_r=0.9,
            min_hotspot_f1=0.85,
            block_spacing_m=160.0,
        )
        b0 = _make_synthetic_run(
            run_id="b0",
            experiment_id="B0",
            city_id="delhi_ncr",
            vel=vel,
            mask=mask,
            transform=tf,
            compute_wall_sec=50.0,
        )
        bad_city = _make_synthetic_run(
            run_id="c1",
            experiment_id="EXP-1",
            city_id="kolkata",
            vel=vel,
            mask=mask,
            transform=tf,
            compute_wall_sec=20.0,
        )
        with self.assertRaises(EvaluationContractError):
            evaluate_against_baseline(b0, bad_city, gate)

        bad_track = _make_synthetic_run(
            run_id="c2",
            experiment_id="EXP-2",
            city_id="delhi_ncr",
            vel=vel,
            mask=mask,
            transform=tf,
            compute_wall_sec=20.0,
            held_constant={"track": "T999"},
        )
        with self.assertRaises(EvaluationContractError):
            evaluate_against_baseline(b0, bad_track, gate)

        # Unpaired cost-only serialization attempt must fail loudly
        incomplete_result = PairedEvaluationResult(
            run_id="x",
            experiment_id="EXP-X",
            city_id="delhi_ncr",
            config_hash="h",
            baseline_ref_id="B0",
            is_baseline=False,
            status="COMPLETED",
            cache_state="cold",
            resampling_method="block_average",
            block_spacing_m=500.0,
            varied_parameters={},
            held_constant={},
            cost=CostSummary(download_time_sec=1.0, compute_wall_sec=10.0),
            compute_time_delta_pct=-50.0,
            peak_rss_delta_pct=None,
            valid_pixel_retention_pct=None,
            mask_diff_pct=None,
            bias_mmyr=None,
            rmse_mmyr=None,
            mae_mmyr=None,
            spatial_corr_block_pearson=None,
            spatial_corr_block_spearman=None,
            n_effective_blocks=None,
            hotspot_precision=None,
            hotspot_recall=None,
            hotspot_f1=None,
            delta_peak_hotspot_mmyr=None,
            median_vel_std_mmyr=None,
            median_temporal_coherence=None,
            stable_area_std_mmyr=None,
            b1_hotspot_overlap_status="NOT_CONFIGURED",
            asc_desc_consistency_r=None,
            cgwb_correlation_note="N/A",
            gnss_rmse_mmyr=None,
            gnss_mae_mmyr=None,
            validation_grade="C",
            grade_caveat=GRADE_C_CAVEAT,
        )
        with self.assertRaises(EvaluationContractError):
            validate_paired_reporting(incomplete_result)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(EvaluationContractError):
                export_evaluation_report([incomplete_result], tmp)

    def test_no_passing_config_reported_openly_and_separate_city_transfer(self) -> None:
        # Verify identify_pareto_frontier reports 'No Passing Configuration Found' openly
        # and transfer_matrix keeps separate rows per city without averaging across cities.
        vel, mask, tf = _make_synthetic_bowl_grid(rows=16, cols=16, pixel_m=40.0)
        gate = GateConfig(
            status="LOCKED",
            min_coverage_pct=99.0,
            max_rmse_mmyr=0.01,
            max_abs_bias_mmyr=0.01,
            min_spatial_r=0.999,
            min_hotspot_f1=0.99,
            block_spacing_m=160.0,
        )
        b0_del = _make_synthetic_run(
            run_id="b0_d",
            experiment_id="B0",
            city_id="delhi_ncr",
            vel=vel,
            mask=mask,
            transform=tf,
            compute_wall_sec=100.0,
        )
        exp_del = _make_synthetic_run(
            run_id="e_d",
            experiment_id="EXP-1",
            city_id="delhi_ncr",
            vel=vel + 2.0,
            mask=mask,
            transform=tf,
            compute_wall_sec=40.0,
        )
        b0_kol = _make_synthetic_run(
            run_id="b0_k",
            experiment_id="B0",
            city_id="kolkata",
            vel=vel * 0.2,
            mask=mask,
            transform=tf,
            compute_wall_sec=120.0,
        )
        exp_kol = _make_synthetic_run(
            run_id="e_k",
            experiment_id="EXP-1",
            city_id="kolkata",
            vel=vel * 0.2 + 1.5,
            mask=mask,
            transform=tf,
            compute_wall_sec=50.0,
        )

        r_del = evaluate_against_baseline(b0_del, exp_del, gate)
        r_kol = evaluate_against_baseline(b0_kol, exp_kol, gate)
        pareto = identify_pareto_frontier([r_del, r_kol])
        self.assertIsNone(pareto.selected_experiment_id)
        self.assertEqual(pareto.selection_status, "No Passing Configuration Found")

        with tempfile.TemporaryDirectory() as tmp:
            rep = export_evaluation_report([r_del, r_kol], tmp, gate_config=gate)
            with rep.transfer_matrix_path.open("r", encoding="utf-8") as fh:
                t_rows = list(csv.DictReader(fh))
            self.assertEqual([r["city_id"] for r in t_rows], ["delhi_ncr", "kolkata"])

    def test_validation_grades_a_b_c_inside_evaluate_against_baseline(self) -> None:
        vel, mask, tf = _make_synthetic_bowl_grid(
            rows=16, cols=16, pixel_m=40.0, peak_mmyr=-35.0, noise_std=0.2
        )
        stable_mask = np.zeros_like(mask)
        stable_mask[:4, :4] = True
        gate = GateConfig(
            status="LOCKED",
            min_coverage_pct=80.0,
            max_rmse_mmyr=2.0,
            max_abs_bias_mmyr=1.0,
            min_spatial_r=0.85,
            min_hotspot_f1=0.80,
            block_spacing_m=160.0,
        )
        b0 = _make_synthetic_run(
            run_id="b0",
            experiment_id="B0",
            city_id="delhi_ncr",
            vel=vel,
            mask=mask,
            transform=tf,
            compute_wall_sec=100.0,
        )
        cand = _make_synthetic_run(
            run_id="c1",
            experiment_id="EXP-1",
            city_id="delhi_ncr",
            vel=vel + 0.1,
            mask=mask,
            transform=tf,
            compute_wall_sec=50.0,
        )

        # Grade C when no external geodetic/proxy evidence is passed
        res_c = evaluate_against_baseline(
            b0, cand, gate, stable_mask_b0=stable_mask, stable_mask_cand=stable_mask
        )
        self.assertEqual(res_c.validation_grade, "C")
        self.assertEqual(res_c.grade_caveat, GRADE_C_CAVEAT)

        # Grade B when asc/desc partner is provided
        partner = RasterGrid(vel * 0.95, mask, crs_epsg=32643, transform=tf)
        res_b = evaluate_against_baseline(
            b0,
            cand,
            gate,
            stable_mask_b0=stable_mask,
            stable_mask_cand=stable_mask,
            asc_or_desc_partner=partner,
        )
        self.assertEqual(res_b.validation_grade, "B")
        self.assertEqual(res_b.grade_caveat, GRADE_B_CAVEAT)
        self.assertGreater(res_b.asc_desc_consistency_r or 0.0, 0.99)

        # Grade A when time-overlapping GNSS estimate is provided
        gnss_text = "\n".join(
            [
                f"DELH 23JAN01 {2023.0 + i * 0.25:.4f} 59945 2243 0 77.1 0 {0.001 * i:.6f} 0 0.0 0 {-0.005 * i:.6f} 0 0.001 0.001 0.002"
                for i in range(5)
            ]
        )
        gnss_est = parse_unr_tenv3(gnss_text)
        res_a = evaluate_against_baseline(
            b0,
            cand,
            gate,
            stable_mask_b0=stable_mask,
            stable_mask_cand=stable_mask,
            gnss_stations=[gnss_est],
            station_utm_xy={"DELH": (700320.0, 3159680.0)},
        )
        self.assertEqual(res_a.validation_grade, "A")
        self.assertEqual(res_a.grade_caveat, GRADE_A_CAVEAT)
        self.assertIsNotNone(res_a.gnss_rmse_mmyr)


if __name__ == "__main__":
    unittest.main()
