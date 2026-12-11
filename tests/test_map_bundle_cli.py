"""Unit and integration tests for MOD-09 map bundle CLI (scripts/export_map_bundle.py)."""

from __future__ import annotations

import importlib.util
import json
import runpy
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from dhara_drishti.deformation import SENTINEL1_C_BAND_WAVELENGTH_M, estimate_deformation
from dhara_drishti.interferometry import (
    EpochMeta,
    NetworkConfig,
    build_pair_network,
    run_interferometry_and_unwrap,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "export_map_bundle.py"
load_deformation_product_manifest = runpy.run_path(str(SCRIPT))["load_deformation_product_manifest"]

HAS_GEO_AND_MPL = all(
    importlib.util.find_spec(pkg) is not None for pkg in ("rasterio", "pyproj", "matplotlib")
)


def _create_mod06_output(root: Path) -> Path:
    t0 = date(2024, 1, 1)
    epochs = [EpochMeta(f"E{i:02d}", t0 + timedelta(days=36 * i)) for i in range(6)]
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=72))
    yy, xx = np.mgrid[0:16, 0:16]
    vel_mmyr = -30.0 * np.exp(-((yy - 8.0) ** 2 + (xx - 8.0) ** 2) / (2 * 3.0**2))
    vel_rel = vel_mmyr - vel_mmyr[0, 0]
    speckle = np.random.default_rng(9).uniform(-np.pi, np.pi, size=(16, 16))
    wl = SENTINEL1_C_BAND_WAVELENGTH_M
    slc_cube = np.stack(
        [
            np.exp(
                1j
                * (
                    speckle
                    - (4.0 * np.pi / wl)
                    * ((vel_rel * ((ep.acquisition_date - t0).days / 365.25)) / 1000.0)
                )
            )
            for ep in epochs
        ],
        axis=0,
    ).astype(np.complex64)
    transform = (25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0)
    cfg = {
        "run_id": "DELHI_BUNDLE_TEST",
        "experiment_id": "B0",
        "config_hash": "0123456789abcdef",
        "city": {
            "city_id": "delhi_ncr",
            "utm_epsg": 32643,
            "reference_rc": [0, 0],
            "reference_latlon": [28.61, 77.03],
        },
        "pipeline": {
            "unwrapper": "poisson_dct_synthetic",
            "multilook_looks": (1, 1),
            "pre_unwrap_coherence_min": 0.4,
            "coherence_window": (3, 3),
            "min_temporal_coherence": 0.7,
            "wavelength_m": wl,
            "coherence_weights": True,
        },
    }
    unw = run_interferometry_and_unwrap(
        stack={"slc_cube": slc_cube, "crs_epsg": 32643, "transform": transform},
        network=net,
        config=cfg,
        work_dir=root / "mod05",
    )
    def_dir = root / "mod06"
    prod = estimate_deformation(unw, config=cfg, work_dir=def_dir)
    return prod.artifact_paths["manifest_json"]


def test_load_deformation_product_manifest_hydrates_mod06_output(tmp_path: Path) -> None:
    manifest_json = _create_mod06_output(tmp_path)
    hydrated = load_deformation_product_manifest(manifest_json)
    assert hydrated.run_id == "DELHI_BUNDLE_TEST"
    assert hydrated.crs_epsg == 32643
    assert hydrated.geometry == "LOS"
    assert hydrated.velocity_los_mmyr.shape == (16, 16)
    assert int(np.count_nonzero(hydrated.quality_mask)) > 0


@pytest.mark.skipif(
    not HAS_GEO_AND_MPL,
    reason="Requires rasterio, pyproj, and matplotlib for GeoTIFF and figure export",
)
def test_export_map_bundle_cli_end_to_end_with_eval_and_int_checks(tmp_path: Path) -> None:
    manifest_json = _create_mod06_output(tmp_path)
    eval_path = tmp_path / "eval_results.json"
    eval_path.write_text(
        json.dumps(
            [
                {
                    "experiment_id": "B0",
                    "city_id": "delhi_ncr",
                    "cache_state": "cold",
                    "gate_verdict": "BASELINE",
                    "validation_grade": "C",
                    "computational_cost": {
                        "compute_wall_sec": 300.0,
                        "download_time_sec": 40.0,
                        "peak_rss_gb": 1.2,
                    },
                    "output_quality_vs_b0": {
                        "rmse_mmyr": 0.0,
                        "bias_mmyr": 0.0,
                        "valid_pixel_retention_pct": 100.0,
                    },
                },
                {
                    "experiment_id": "D3-001",
                    "city_id": "delhi_ncr",
                    "cache_state": "warm_coreg",
                    "gate_verdict": "PASS",
                    "validation_grade": "C",
                    "computational_cost": {
                        "compute_wall_sec": 120.0,
                        "download_time_sec": 0.0,
                        "peak_rss_gb": 0.9,
                    },
                    "output_quality_vs_b0": {
                        "rmse_mmyr": 1.4,
                        "bias_mmyr": -0.2,
                        "valid_pixel_retention_pct": 95.0,
                    },
                },
            ]
        ),
        encoding="utf-8",
    )
    bundle_out = tmp_path / "bundle_out"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(manifest_json),
            str(bundle_out),
            "--city",
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            "--eval-json",
            str(eval_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    summary = json.loads((bundle_out / "map_bundle_summary.json").read_text(encoding="utf-8"))
    assert summary["int2_status"] == "PASSED"
    assert summary["int3_status"] == "PASSED"
    assert Path(summary["city_figure_png"]).is_file()
    assert Path(summary["cost_quality_figure_png"]).is_file()
    assert Path(summary["geotiffs"]["velocity_geotiff"]).is_file()


@pytest.mark.skipif(
    not HAS_GEO_AND_MPL,
    reason="Requires rasterio, pyproj, and matplotlib for GeoTIFF and X2 CGWB overlay",
)
def test_export_map_bundle_cli_x2_cgwb_wells_json(tmp_path: Path) -> None:
    from pyproj import Transformer

    manifest_json = _create_mod06_output(tmp_path)
    to_wgs84 = Transformer.from_crs("EPSG:32643", "EPSG:4326", always_xy=True)
    lon1, lat1 = to_wgs84.transform(700200.0, 3169800.0)
    lon2, lat2 = to_wgs84.transform(700250.0, 3169750.0)
    wells_path = tmp_path / "cgwb_wells.json"
    wells_path.write_text(
        json.dumps(
            [
                {
                    "station_id": "CGWB_SYN_01",
                    "latitude": lat1,
                    "longitude": lon1,
                    "trend_mbgl_per_yr": 0.45,
                    "mean_depth_mbgl": 12.3,
                    "observation_span": "2021-01-01..2022-12-31",
                },
                {
                    "station_id": "CGWB_SYN_02",
                    "latitude": lat2,
                    "longitude": lon2,
                    "trend_mbgl_per_yr": 0.15,
                },
            ]
        ),
        encoding="utf-8",
    )
    bundle_out = tmp_path / "bundle_x2"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(manifest_json),
            str(bundle_out),
            "--cgwb-wells-json",
            str(wells_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    summary = json.loads((bundle_out / "map_bundle_summary.json").read_text(encoding="utf-8"))
    assert summary["x2_matched_wells"] >= 1
    assert Path(summary["x2_summary_json"]).is_file()
    assert Path(summary["x2_figure_png"]).is_file()


@pytest.mark.skipif(
    not HAS_GEO_AND_MPL,
    reason="Requires rasterio, pyproj, and matplotlib for INT-4 release CLI",
)
def test_export_map_bundle_accepts_gate_verdict_runs_and_int4_cli(tmp_path: Path) -> None:
    manifest_json = _create_mod06_output(tmp_path)
    gate_verdict_path = tmp_path / "gate_verdict.json"
    gate_verdict_path.write_text(
        json.dumps(
            {
                "gate_config": {"status": "LOCKED"},
                "runs": [
                    {
                        "experiment_id": "B0",
                        "city_id": "delhi_ncr",
                        "cache_state": "cold",
                        "gate_verdict": "BASELINE",
                        "validation_grade": "C",
                        "computational_cost": {
                            "compute_wall_sec": 300.0,
                            "download_time_sec": 40.0,
                            "peak_rss_gb": 1.2,
                        },
                        "output_quality_vs_b0": {
                            "rmse_mmyr": 0.0,
                            "bias_mmyr": 0.0,
                            "valid_pixel_retention_pct": 100.0,
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    bundle_out = tmp_path / "bundle_runs"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(manifest_json),
            str(bundle_out),
            "--eval-json",
            str(gate_verdict_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    summary = json.loads((bundle_out / "map_bundle_summary.json").read_text(encoding="utf-8"))
    assert summary["int3_status"] == "PASSED"

    int4_script = REPO_ROOT / "scripts" / "verify_int4_release.py"
    int4_out = tmp_path / "int4_out"
    proc_int4 = subprocess.run(
        [
            sys.executable,
            str(int4_script),
            "--city-manifest",
            str(manifest_json),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            "C",
            "--out-dir",
            str(int4_out),
            "--eval-json",
            str(gate_verdict_path),
            "--repo-root",
            str(REPO_ROOT),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_int4.returncode == 0, proc_int4.stderr
    int4_report = json.loads((int4_out / "int4_report.json").read_text(encoding="utf-8"))
    assert int4_report["status"] == "PASSED"


def test_load_manifest_recovers_placeholder_zero_reference_rc(tmp_path: Path) -> None:
    pytest.importorskip("pyproj")
    from pyproj import Transformer

    manifest_json = _create_mod06_output(tmp_path)
    raw = json.loads(manifest_json.read_text(encoding="utf-8"))
    # Project pixel (row=9, col=11) into WGS84 so placeholder [0, 0] should resolve to [9, 11].
    a, _, c, _, e, f = raw["transform"]
    x_utm = c + 11 * a
    y_utm = f + 9 * e
    lon, lat = Transformer.from_crs(
        f"EPSG:{raw['crs_epsg']}", "EPSG:4326", always_xy=True
    ).transform(x_utm, y_utm)
    raw["reference_rc"] = [0, 0]
    raw["reference_latlon"] = [lat, lon]
    manifest_json.write_text(json.dumps(raw), encoding="utf-8")

    hydrated = load_deformation_product_manifest(manifest_json)
    assert hydrated.reference_rc == (9, 11)


@pytest.mark.skipif(
    not HAS_GEO_AND_MPL,
    reason="Requires rasterio, pyproj, and matplotlib for X1 NISAR CLI check",
)
def test_export_map_bundle_and_int4_cli_x1_nisar_raster(tmp_path: Path) -> None:
    import rasterio
    from rasterio.transform import from_origin

    manifest_json = _create_mod06_output(tmp_path)
    nisar_tif = tmp_path / "synthetic_nisar_gunw.tif"
    yy, xx = np.mgrid[0:16, 0:16]
    nisar_arr = (-25.0 * np.exp(-((yy - 8.0) ** 2 + (xx - 8.0) ** 2) / (2 * 3.0**2))).astype(
        np.float32
    )
    with rasterio.open(
        nisar_tif,
        "w",
        driver="GTiff",
        height=16,
        width=16,
        count=1,
        dtype="float32",
        crs="EPSG:32643",
        transform=from_origin(700000.0, 3170000.0, 25.0, 25.0),
        nodata=float("nan"),
    ) as dst:
        dst.write(nisar_arr, 1)

    bundle_out = tmp_path / "bundle_x1"
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(manifest_json),
            str(bundle_out),
            "--nisar-raster",
            str(nisar_tif),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    summary = json.loads((bundle_out / "map_bundle_summary.json").read_text(encoding="utf-8"))
    assert Path(summary["x1_summary_json"]).is_file()
    assert Path(summary["x1_figure_png"]).is_file()
    assert Path(summary["x1_aligned_geotiff"]).is_file()
    assert summary["x1_overlap_pct"] == pytest.approx(100.0)

    int4_out = tmp_path / "int4_x1"
    proc_int4 = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "verify_int4_release.py"),
            "--city-manifest",
            str(manifest_json),
            str(REPO_ROOT / "configs" / "cities" / "delhi_ncr.yaml"),
            "C",
            "--out-dir",
            str(int4_out),
            "--nisar-raster",
            str(nisar_tif),
            "--repo-root",
            str(REPO_ROOT),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_int4.returncode == 0, proc_int4.stderr
    int4_report = json.loads((int4_out / "int4_report.json").read_text(encoding="utf-8"))
    assert int4_report["status"] == "PASSED"
    assert "X1_nisar_overlay" in int4_report["checks_passed"]
