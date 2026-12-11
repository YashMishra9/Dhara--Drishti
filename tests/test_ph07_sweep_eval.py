"""Unit and end-to-end integration tests for PH-07 sweep and PH-08 transfer evaluation CLI.

All raster, runner directory, and cost fixtures in this module are clearly labeled
SYNTHETIC TEST FIXTURES running cleanly on pure CPU.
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
import yaml

from dhara_drishti.evaluation import GateConfigError, load_gate_config
from dhara_drishti.evaluation.cgwb import _project_wgs84_to_utm


def _load_ph07_module():
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_ph07_sweep_eval.py"
    spec = importlib.util.spec_from_file_location("run_ph07_sweep_eval", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ph07_mod = _load_ph07_module()
REPO_ROOT = Path(__file__).resolve().parents[1]


def _write_synthetic_runner_dir(
    target_dir: Path,
    *,
    city_id: str,
    utm_epsg: int,
    experiment_id: str,
    vel: np.ndarray | None,
    transform: tuple[float, float, float, float, float, float],
    compute_wall_sec: float,
    pipeline_overrides: dict | None = None,
    status: str = "COMPLETED",
) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    pipeline = {
        "network_strategy": "dense_sbas",
        "multilook_looks": [9, 3],
        "pre_unwrap_coherence_min": 0.0,
    }
    if pipeline_overrides:
        pipeline.update(pipeline_overrides)

    (target_dir / "run_config.json").write_text(
        json.dumps({"city_id": city_id, "experiment_id": experiment_id, "pipeline": pipeline}),
        encoding="utf-8",
    )
    (target_dir / "hardware_env.json").write_text(
        json.dumps({"platform": "SYNTHETIC_CPU", "cpu_logical": 8}), encoding="utf-8"
    )
    (target_dir / "stage_metrics.json").write_text(
        json.dumps([{"stage_name": "interferometry", "wall_sec": compute_wall_sec}]),
        encoding="utf-8",
    )
    with (target_dir / "cost_ledger.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "run_id",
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
                "run_id": target_dir.name,
                "download_time_sec": "0.0",
                "compute_wall_sec": str(compute_wall_sec),
                "peak_rss_gb": "4.0",
                "peak_scratch_gb": "2.0",
                "retained_output_gb": "0.1",
            }
        )

    artifacts: dict[str, str] = {}
    if status == "COMPLETED" and vel is not None:
        npz_path = target_dir / "bundle.npz"
        mask = np.ones_like(vel, dtype=bool)
        np.savez(
            npz_path,
            velocity_los_mmyr=vel,
            velocity_std_mmyr=np.full_like(vel, 0.5),
            temporal_coherence=np.full_like(vel, 0.85),
            quality_mask=mask,
        )
        (target_dir / "deformation_manifest.json").write_text(
            json.dumps(
                {
                    "crs_epsg": utm_epsg,
                    "transform": list(transform),
                    "geometry": "LOS",
                    "units": "mm/yr",
                }
            ),
            encoding="utf-8",
        )
        artifacts["bundle_npz"] = npz_path.name

    (target_dir / "run_summary.json").write_text(
        json.dumps(
            {
                "run_id": target_dir.name,
                "city_id": city_id,
                "experiment_id": experiment_id,
                "config_hash": f"hash_{experiment_id}",
                "status": status,
                "cache_state": "warm_coreg" if experiment_id != "B0" else "cold",
                "held_constant": {"utm_epsg": utm_epsg, "relative_orbit": 27},
                "deformation_artifacts": artifacts,
                "failed_stage": None if status == "COMPLETED" else "unwrap",
                "error_message": None if status == "COMPLETED" else "Simulated failure",
            }
        ),
        encoding="utf-8",
    )
    return target_dir


class TestPh07SweepAndPh08TransferEval(unittest.TestCase):
    def test_unlocked_gate_rejected_and_repo_gate_locked(self) -> None:
        repo_gate = load_gate_config(REPO_ROOT / "configs" / "gates" / "quality_gate.yaml")
        self.assertEqual(repo_gate.status, "LOCKED")
        with tempfile.TemporaryDirectory() as tmp:
            unlocked_path = Path(tmp) / "unlocked_gate.yaml"
            unlocked_path.write_text("status: TO_BE_DEFINED_AFTER_BASELINE\n", encoding="utf-8")
            unlocked = load_gate_config(unlocked_path)
            with self.assertRaises(GateConfigError):
                ph07_mod.evaluate_city_sweep(
                    ph07_mod.CitySweepBatchSpec("delhi_ncr", 32643, None, Path(tmp), ()),
                    unlocked,
                    out_dir=Path(tmp) / "out",
                )

    def test_multicity_sweep_and_transfer_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gate_path = root / "locked_gate.yaml"
            gate_path.write_text(
                yaml.safe_dump(
                    {
                        "status": "LOCKED",
                        "min_coverage_pct": 85.0,
                        "max_rmse_mmyr": 3.0,
                        "max_abs_bias_mmyr": 1.0,
                        "min_spatial_r": 0.85,
                        "min_hotspot_f1": 0.80,
                        "block_spacing_m": 160.0,
                        "hotspot_threshold_mmyr": 10.0,
                    }
                ),
                encoding="utf-8",
            )
            gate = load_gate_config(gate_path)

            # SYNTHETIC TEST FIXTURES for Delhi NCR + Ahmedabad
            rows, cols = 24, 24
            rr, cc = np.indices((rows, cols), dtype=np.float64)
            bowl = -40.0 * np.exp(-(((rr - 12.0) ** 2 + (cc - 12.0) ** 2) / (2.0 * 3.0**2)))

            x0, y0 = _project_wgs84_to_utm(28.58, 77.02, 32643)
            tf_del = (40.0, 0.0, x0, 0.0, -40.0, y0)
            b0_del = _write_synthetic_runner_dir(
                root / "del_b0",
                city_id="delhi_ncr",
                utm_epsg=32643,
                experiment_id="B0",
                vel=bowl,
                transform=tf_del,
                compute_wall_sec=100.0,
            )
            exp1_del = _write_synthetic_runner_dir(
                root / "del_exp1",
                city_id="delhi_ncr",
                utm_epsg=32643,
                experiment_id="EXP-1",
                vel=bowl + 0.1,
                transform=tf_del,
                compute_wall_sec=45.0,
                pipeline_overrides={"network_strategy": "redundant_k"},
            )
            exp_fail = _write_synthetic_runner_dir(
                root / "del_fail",
                city_id="delhi_ncr",
                utm_epsg=32643,
                experiment_id="EXP-FAIL",
                vel=None,
                transform=tf_del,
                compute_wall_sec=10.0,
                status="FAILED",
            )

            xa, ya = _project_wgs84_to_utm(23.08, 72.52, 32643)
            tf_ahm = (40.0, 0.0, xa, 0.0, -40.0, ya)
            b0_ahm = _write_synthetic_runner_dir(
                root / "ahm_b0",
                city_id="ahmedabad",
                utm_epsg=32643,
                experiment_id="B0",
                vel=bowl * 0.6,
                transform=tf_ahm,
                compute_wall_sec=80.0,
            )
            exp1_ahm = _write_synthetic_runner_dir(
                root / "ahm_exp1",
                city_id="ahmedabad",
                utm_epsg=32643,
                experiment_id="EXP-1",
                vel=bowl * 0.6 + 0.1,
                transform=tf_ahm,
                compute_wall_sec=40.0,
                pipeline_overrides={"network_strategy": "redundant_k"},
            )

            out_dir = root / "transfer_report"
            report = ph07_mod.evaluate_multicity_transfer(
                [
                    ph07_mod.CitySweepBatchSpec(
                        "delhi_ncr", 32643, None, b0_del, (exp1_del, exp_fail)
                    ),
                    ph07_mod.CitySweepBatchSpec("ahmedabad", 32643, None, b0_ahm, (exp1_ahm,)),
                ],
                gate,
                out_dir=out_dir,
            )

            verdict_by_city_exp = {
                (r.city_id, r.experiment_id): r.gate_verdict for r in report.results
            }
            self.assertEqual(verdict_by_city_exp[("delhi_ncr", "B0")], "BASELINE")
            self.assertEqual(verdict_by_city_exp[("delhi_ncr", "EXP-1")], "PASS")
            self.assertEqual(verdict_by_city_exp[("delhi_ncr", "EXP-FAIL")], "FAIL")
            self.assertEqual(verdict_by_city_exp[("ahmedabad", "EXP-1")], "PASS")

            # Verify varied_parameters captured pipeline diff cleanly
            exp1_rec = next(
                r for r in report.results if r.city_id == "delhi_ncr" and r.experiment_id == "EXP-1"
            )
            self.assertEqual(exp1_rec.varied_parameters, {"network_strategy": "redundant_k"})

            self.assertTrue(report.comparison_table_path.is_file())
            self.assertTrue(report.transfer_matrix_path.is_file())
            with report.transfer_matrix_path.open("r", encoding="utf-8", newline="") as fh:
                trows = list(csv.DictReader(fh))
            self.assertEqual(len(trows), 5)

    def test_mod06_arrays_npz_and_stage_metrics_compute_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "runner_b0"
            def_dir = run_dir / "deformation"
            def_dir.mkdir(parents=True)

            rows, cols = 12, 12
            vel = np.full((rows, cols), -12.0, dtype=np.float32)
            std = np.full((rows, cols), 0.5, dtype=np.float32)
            coh = np.full((rows, cols), 0.9, dtype=np.float32)
            mask = np.ones((rows, cols), dtype=bool)
            np.savez(
                def_dir / "deformation_products.npz",
                velocity_los_mmyr=vel,
                velocity_std_mmyr=std,
                temporal_coherence=coh,
                quality_mask=mask,
            )
            tf = [40.0, 0.0, 700000.0, 0.0, -40.0, 3170000.0]
            (def_dir / "deformation_manifest.json").write_text(
                json.dumps(
                    {
                        "crs_epsg": 32643,
                        "transform": tf,
                        "geometry": "LOS",
                        "units": "mm/yr",
                        "artifacts": {"arrays_npz": "deformation_products.npz"},
                    }
                ),
                encoding="utf-8",
            )
            (run_dir / "stage_metrics.json").write_text(
                json.dumps(
                    [
                        {"stage_name": "download", "kind": "download", "wall_sec": 30.0},
                        {"stage_name": "tops_stack", "kind": "compute", "wall_sec": 70.0},
                        {"stage_name": "repack", "kind": "repackaging", "wall_sec": 20.0},
                    ]
                ),
                encoding="utf-8",
            )
            with (run_dir / "cost_ledger.csv").open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=["download_time_sec", "peak_rss_gb"])
                writer.writeheader()
                writer.writerow({"download_time_sec": "30.0", "peak_rss_gb": "1.1"})

            manifest = ph07_mod._load_manifest_namespace(
                run_dir, {"status": "COMPLETED"}, fallback_epsg=32643
            )
            self.assertIsNotNone(manifest)
            self.assertEqual(manifest.crs_epsg, 32643)
            self.assertEqual(tuple(manifest.transform), tuple(tf))

            ledger = ph07_mod._load_cost_ledger_namespace(run_dir, {"status": "COMPLETED"})
            # Must sum ONLY compute + repackaging (70 + 20 = 90), excluding download (30).
            self.assertAlmostEqual(ledger.compute_wall_sec, 90.0, places=4)


if __name__ == "__main__":
    unittest.main()
