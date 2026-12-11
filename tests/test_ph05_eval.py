"""Unit tests for B1 hotspot presets, UTM projection, reference screening, and PH-05 eval.

All raster and cost inputs in this module are clearly labeled SYNTHETIC TEST FIXTURES
running on pure CPU without network calls or satellite binaries.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from dhara_drishti.evaluation import (
    GRADE_C_CAVEAT,
    RasterGrid,
    load_b1_hotspot_zones,
    load_gate_config,
    screen_reference_point,
    wgs84_bbox_to_utm,
    wgs84_to_utm_xy,
)


def _load_ph05_module():
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_ph05_baseline_eval.py"
    spec = importlib.util.spec_from_file_location("run_ph05_baseline_eval", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ph05_mod = _load_ph05_module()
REPO_ROOT = Path(__file__).resolve().parents[1]


class TestB1HotspotsAndPh05Eval(unittest.TestCase):
    def test_wgs84_to_utm_and_b1_presets(self) -> None:
        # Locked Delhi reference_latlon [28.61767377, 77.03389746] in EPSG:32643
        x_del, y_del = wgs84_to_utm_xy(28.61767377, 77.03389746, 32643)
        self.assertGreater(x_del, 695000.0)
        self.assertLess(x_del, 705000.0)
        self.assertGreater(y_del, 3160000.0)
        self.assertLess(y_del, 3175000.0)

        b1_path = REPO_ROOT / "configs" / "evaluation" / "b1_hotspots.yaml"
        del_primary = load_b1_hotspot_zones(b1_path, "delhi_ncr", primary_only=True)
        del_all = load_b1_hotspot_zones(b1_path, "delhi_ncr", primary_only=False)
        self.assertEqual(len(del_primary), 1)
        self.assertEqual(del_primary[0].name, "Kapashera_Bijwasan_SW")
        self.assertEqual(len(del_all), 3)

        # Verify Kapashera zone sits inside SW Delhi UTM bounds
        aoi_utm = wgs84_bbox_to_utm((77.00, 28.48, 77.13, 28.62), 32643)
        kx0, ky0, kx1, ky1 = del_primary[0].utm_bbox or (0.0, 0.0, 0.0, 0.0)
        self.assertGreaterEqual(kx0, aoi_utm[0] - 200.0)
        self.assertLessEqual(kx1, aoi_utm[2] + 200.0)
        self.assertGreaterEqual(ky0, aoi_utm[1] - 200.0)
        self.assertLessEqual(ky1, aoi_utm[3] + 200.0)

        ahm_zones = load_b1_hotspot_zones(b1_path, "ahmedabad", primary_only=True)
        kol_zones = load_b1_hotspot_zones(b1_path, "kolkata", primary_only=True)
        self.assertEqual(len(ahm_zones), 2)
        self.assertEqual(len(kol_zones), 1)
        self.assertEqual(kol_zones[0].expected_sign, "negative")

    def test_screen_reference_point_checks(self) -> None:
        xmin, ymin, xmax, ymax = wgs84_bbox_to_utm((77.00, 28.48, 77.13, 28.62), 32643)
        px = 150.0
        cols = int((xmax - xmin) / px) + 1
        rows = int((ymax - ymin) / px) + 1
        tf = (px, 0.0, xmin, 0.0, -px, ymax)

        vel = np.zeros((rows, cols), dtype=np.float64)
        mask = np.ones((rows, cols), dtype=bool)
        coh = np.full((rows, cols), 0.85, dtype=np.float64)
        grid = RasterGrid(vel, mask, crs_epsg=32643, transform=tf, temporal_coherence=coh)

        ok = screen_reference_point(
            grid,
            (28.61767377, 77.03389746),
            backup_latlon=(28.60867294, 77.07993722),
            sigma_stable_mmyr=1.0,
        )
        self.assertEqual(ok.status, "PASS")
        self.assertTrue(ok.is_interior)
        self.assertTrue(ok.is_valid_finite)

        # Low coherence should FAIL screening
        bad_coh = coh.copy()
        assert ok.ref_row_col is not None
        bad_coh[ok.ref_row_col] = 0.45
        bad_grid = RasterGrid(vel, mask, crs_epsg=32643, transform=tf, temporal_coherence=bad_coh)
        bad_res = screen_reference_point(
            bad_grid,
            (28.61767377, 77.03389746),
            min_temporal_coherence=0.70,
        )
        self.assertEqual(bad_res.status, "FAIL")

    def test_evaluate_baseline_bundle_synthetic_delhi(self) -> None:
        xmin, ymin, xmax, ymax = wgs84_bbox_to_utm((77.00, 28.48, 77.13, 28.62), 32643)
        px = 40.0
        cols = int((xmax - xmin) / px) + 1
        rows = int((ymax - ymin) / px) + 1
        tf = (px, 0.0, xmin, 0.0, -px, ymax)

        # SYNTHETIC TEST FIXTURE: -90 mm/yr subsidence cone centered at Kapashera (28.515N, 77.08E)
        kx, ky = wgs84_to_utm_xy(28.515, 77.080, 32643)
        xs = xmin + (np.arange(cols, dtype=np.float64) + 0.5) * px
        ys = ymax - (np.arange(rows, dtype=np.float64) + 0.5) * px
        x_grid, y_grid = np.meshgrid(xs, ys)
        rng = np.random.default_rng(7)
        noise = rng.normal(0.0, 0.6, size=(rows, cols))
        bowl = -90.0 * np.exp(-((x_grid - kx) ** 2 + (y_grid - ky) ** 2) / (2.0 * 1200.0**2))
        vel = bowl + noise
        # Anchor synthetic ref + backup pixels deterministically near 0 mm/yr on stable ground
        for lat_p, lon_p in ((28.61864281, 77.03276062), (28.60867294, 77.07993722)):
            px_x, px_y = wgs84_to_utm_xy(lat_p, lon_p, 32643)
            vel[int((px_y - ymax) / -px), int((px_x - xmin) / px)] = 0.05
        std = np.full((rows, cols), 0.8, dtype=np.float64)
        coh = np.full((rows, cols), 0.82, dtype=np.float64)
        mask = np.ones((rows, cols), dtype=bool)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            npz_path = tmp_dir / "b0_synthetic.npz"
            np.savez(
                npz_path,
                velocity_los_mmyr=vel,
                velocity_std_mmyr=std,
                temporal_coherence=coh,
                quality_mask=mask,
            )
            manifest_path = tmp_dir / "deformation_manifest.json"
            manifest_path.write_text(
                json.dumps(
                    {
                        "crs_epsg": 32643,
                        "transform": list(tf),
                        "units": "mm/yr",
                        "geometry": "LOS",
                        "artifact_paths": {"bundle_npz": npz_path.name},
                    }
                ),
                encoding="utf-8",
            )
            ledger_path = tmp_dir / "cost_ledger.csv"
            with ledger_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=["stage_name", "wall_sec", "peak_rss_mb"])
                writer.writeheader()
                writer.writerow(
                    {"stage_name": "acquisition_download", "wall_sec": "12.0", "peak_rss_mb": "150"}
                )
                writer.writerow(
                    {"stage_name": "tops_stack", "wall_sec": "100.0", "peak_rss_mb": "2048"}
                )
                writer.writerow(
                    {"stage_name": "snaphu_unwrap", "wall_sec": "200.0", "peak_rss_mb": "3072"}
                )

            out_dir = tmp_dir / "eval_out"
            summary = ph05_mod.evaluate_baseline_bundle(
                manifest_path=manifest_path,
                city_config_path=REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml",
                b1_config_path=REPO_ROOT / "configs" / "evaluation" / "b1_hotspots.yaml",
                output_dir=out_dir,
                cost_ledger_csv=ledger_path,
                block_spacing_m=500.0,
            )

            self.assertEqual(summary["city_id"], "delhi_ncr")
            self.assertEqual(summary["b1_report"]["status"], "PASS")
            self.assertEqual(summary["reference_screen"]["status"], "PASS")
            self.assertEqual(summary["validation_grade"], "C")
            self.assertEqual(summary["grade_caveat"], GRADE_C_CAVEAT)
            self.assertEqual(summary["cost_summary"]["download_time_sec"], 12.0)
            self.assertEqual(summary["cost_summary"]["compute_wall_sec"], 300.0)

            proposed_gate = load_gate_config(out_dir / "quality_gate_proposed.yaml")
            self.assertEqual(proposed_gate.status, "LOCKED")
            # Repo baseline gate is now locked empirically in PH-06 (DEC-12)
            repo_gate = load_gate_config(REPO_ROOT / "configs" / "gates" / "quality_gate.yaml")
            self.assertEqual(repo_gate.status, "LOCKED")

    def test_evaluate_baseline_bundle_supports_mod06_arrays_npz_and_mod02_ledger(self) -> None:
        xmin, ymin, xmax, ymax = wgs84_bbox_to_utm((77.00, 28.48, 77.13, 28.62), 32643)
        px = 80.0
        cols = int((xmax - xmin) / px) + 1
        rows = int((ymax - ymin) / px) + 1
        tf = (px, 0.0, xmin, 0.0, -px, ymax)

        kx, ky = wgs84_to_utm_xy(28.515, 77.080, 32643)
        xs = xmin + (np.arange(cols, dtype=np.float64) + 0.5) * px
        ys = ymax - (np.arange(rows, dtype=np.float64) + 0.5) * px
        x_grid, y_grid = np.meshgrid(xs, ys)
        vel = -90.0 * np.exp(-((x_grid - kx) ** 2 + (y_grid - ky) ** 2) / (2.0 * 1200.0**2))
        for lat_p, lon_p in ((28.61767377, 77.03389746), (28.60867294, 77.07993722)):
            px_x, px_y = wgs84_to_utm_xy(lat_p, lon_p, 32643)
            vel[int((px_y - ymax) / -px), int((px_x - xmin) / px)] = 0.0
        std = np.full((rows, cols), 0.7, dtype=np.float64)
        coh = np.full((rows, cols), 0.85, dtype=np.float64)
        mask = np.ones((rows, cols), dtype=bool)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            npz_path = tmp_dir / "deformation_products.npz"
            np.savez(
                npz_path,
                velocity_los_mmyr=vel,
                velocity_std_mmyr=std,
                temporal_coherence=coh,
                quality_mask=mask,
            )
            manifest_path = tmp_dir / "deformation_manifest.json"
            manifest_path.write_text(
                json.dumps(
                    {
                        "crs_epsg": 32643,
                        "transform": list(tf),
                        "units": "mm/yr",
                        "geometry": "LOS",
                        "artifacts": {"arrays_npz": npz_path.name},
                    }
                ),
                encoding="utf-8",
            )
            ledger_path = tmp_dir / "cost_ledger.csv"
            with ledger_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(
                    fh,
                    fieldnames=["run_id", "download_time_sec", "compute_wall_sec", "peak_rss_gb"],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "run_id": "b0",
                        "download_time_sec": "42.5",
                        "compute_wall_sec": "450.0",
                        "peak_rss_gb": "1.25",
                    }
                )
            (tmp_dir / "stage_metrics.json").write_text(
                json.dumps(
                    [
                        {"stage_name": "download", "kind": "download", "wall_sec": 42.5},
                        {"stage_name": "tops_stack", "kind": "compute", "wall_sec": 150.0},
                        {"stage_name": "snaphu", "kind": "compute", "wall_sec": 300.0},
                        {"stage_name": "inversion_velocity", "kind": "detail", "wall_sec": 95.0},
                    ]
                ),
                encoding="utf-8",
            )

            out_dir = tmp_dir / "eval_out"
            summary = ph05_mod.evaluate_baseline_bundle(
                manifest_path=manifest_path,
                city_config_path=REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml",
                b1_config_path=REPO_ROOT / "configs" / "evaluation" / "b1_hotspots.yaml",
                output_dir=out_dir,
                cost_ledger_csv=ledger_path,
                block_spacing_m=500.0,
            )
            self.assertEqual(summary["cost_summary"]["download_time_sec"], 42.5)
            self.assertEqual(summary["cost_summary"]["compute_wall_sec"], 450.0)
            self.assertEqual(summary["cost_summary"]["peak_rss_gb"], 1.25)
            self.assertEqual(summary["cost_summary"]["stage_wall_sec"]["snaphu"], 300.0)
            self.assertNotIn("inversion_velocity", summary["cost_summary"]["stage_wall_sec"])
            self.assertAlmostEqual(
                sum(summary["cost_summary"]["stage_share_pct"].values()), 100.0, delta=0.1
            )
            self.assertAlmostEqual(
                sum(summary["cost_summary"]["phase_bucket_share_pct"].values()), 100.0, delta=0.1
            )


if __name__ == "__main__":
    unittest.main()
