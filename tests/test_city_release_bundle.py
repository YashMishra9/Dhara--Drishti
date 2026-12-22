"""Unit tests for the PROD-05 city release bundle builder (`scripts/build_city_release_bundle.py`)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

_SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "build_city_release_bundle.py"
_SPEC = importlib.util.spec_from_file_location("build_city_release_bundle", _SCRIPT_PATH)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def _sample_manifest() -> dict:
    return {
        "run_id": "ahmedabad_B0_stage3",
        "city_id": "ahmedabad",
        "experiment_id": "B0",
        "geometry": "LOS",
        "units": "mm/yr",
        "phase_sign_convention": "positive_los_toward_satellite_negative_subsidence",
        "crs_epsg": 32643,
        "transform": [40.0, 0.0, 240000.0, 0.0, -40.0, 2560000.0],
        "shape": [100, 120],
        "epoch_start": "2021-01-04",
        "epoch_end": "2021-01-28",
        "epoch_count": 3,
        "reference_latlon": [23.055, 72.585],
        "valid_pixel_count": 4200,
        "validation_grade": "C",
        "validation_disclaimer": "Grade C: no overlapping 2021-2022 GNSS.",
    }


def _sample_assets(dataset: str = "ph08-b0-ahmedabad-v1") -> list[dict]:
    base = "https://github.com/YashMishra9/Dhara--Drishti/releases/download"
    return [
        {
            "id": _MOD.BAND_METADATA[name]["id"],
            "filename": name,
            "label": _MOD.BAND_METADATA[name]["label"],
            "crs": "EPSG:32643",
            "nodata": _MOD.BAND_METADATA[name]["nodata"],
            "units": _MOD.BAND_METADATA[name]["units"],
            "size_bytes": 1024,
            "sha256": "a" * 64,
            "url": f"{base}/{dataset}/{name}",
            "license": "CC-BY-4.0 / MIT",
        }
        for name in _MOD.BAND_FILENAMES
    ]


@pytest.mark.parametrize("sigma", [0.8, 1.8, 3.8236, 8.5, 14.0])
def test_bins_are_contiguous_and_distinct(sigma: float) -> None:
    threshold = 3.0 * sigma
    vel = _MOD.build_velocity_bins(sigma, threshold)
    std = _MOD.build_uncertainty_bins(sigma)

    assert len(vel) == 7 and vel[0]["min"] is None and vel[-1]["max"] is None
    assert len(std) == 5 and std[0]["min"] == 0.0 and std[-1]["max"] is None
    for bins in (vel, std):
        assert len({b["hex"] for b in bins}) == len(bins)
        for cur, nxt in zip(bins, bins[1:]):
            assert cur["max"] == nxt["min"]
            if cur["min"] is not None:
                assert cur["max"] > cur["min"]


def test_build_release_payload_happy_path_and_validation() -> None:
    entry = _MOD.build_release_payload(
        manifest=_sample_manifest(),
        city_id="ahmedabad",
        aoi_bounds=(72.50, 22.95, 72.65, 23.10),
        utm_epsg=32643,
        relative_orbit=34,
        direction="descending",
        dataset="ph08-b0-ahmedabad-v1",
        pair_count=206,
        dates=["2021-01-04", "2021-01-16", "2021-01-28"],
        sigma_stable_mmyr=4.2,
        asset_entries=_sample_assets(),
    )
    assert entry["version"] == 1
    assert entry["track"] == 34
    assert entry["direction"] == "descending"
    assert "LOS" in entry["meta"]["geometry"]
    assert "descending" in entry["meta"]["geometry"].lower()
    assert entry["meta"]["hotspot_rule"]["threshold_mmyr"] == pytest.approx(12.6)
    assert entry["meta"]["reference_latlon"] == [23.055, 72.585]


def test_build_release_payload_rejects_invalid_inputs() -> None:
    base_kwargs = dict(
        manifest=_sample_manifest(),
        city_id="ahmedabad",
        aoi_bounds=(72.50, 22.95, 72.65, 23.10),
        utm_epsg=32643,
        relative_orbit=34,
        direction="descending",
        dataset="ph08-b0-ahmedabad-v1",
        pair_count=206,
        dates=["2021-01-04", "2021-01-16", "2021-01-28"],
        sigma_stable_mmyr=4.2,
        asset_entries=_sample_assets(),
    )
    with pytest.raises(ValueError, match="outside city AOI"):
        bad = _sample_manifest()
        bad["reference_latlon"] = [28.6, 77.0]
        _MOD.build_release_payload(**{**base_kwargs, "manifest": bad})

    with pytest.raises(ValueError, match="dataset tag"):
        _MOD.build_release_payload(**{**base_kwargs, "dataset": "ph08-b0-wrong-v1"})

    with pytest.raises(ValueError, match="strictly increasing"):
        _MOD.build_release_payload(
            **{**base_kwargs, "dates": ["2021-01-04", "2021-01-04", "2021-01-28"]}
        )

    with pytest.raises(ValueError, match="ordered"):
        _MOD.build_release_payload(
            **{**base_kwargs, "asset_entries": list(reversed(_sample_assets()))}
        )

    with pytest.raises(ValueError, match="min_cluster_pixels"):
        _MOD.build_release_payload(**{**base_kwargs, "min_cluster_pixels": 10})


def test_load_sigma_stable_and_dates(tmp_path: Path) -> None:
    eval_path = tmp_path / "ph05_baseline_eval.json"
    eval_path.write_text(
        json.dumps({"baseline_signal_stats": {"stable_area_std_mmyr": 3.456}}),
        encoding="utf-8",
    )
    assert _MOD.load_sigma_stable_from_ph05(eval_path) == pytest.approx(3.456)

    manifest_dates = tmp_path / "deformation_manifest.json"
    manifest_dates.write_text(
        json.dumps({"epoch_dates": ["2021-01-04", "2021-01-16", "2021-01-28"]}),
        encoding="utf-8",
    )
    assert _MOD.load_iso_dates(manifest_dates) == ["2021-01-04", "2021-01-16", "2021-01-28"]


def test_extract_grid_history_cells_shape_and_null_epoch() -> None:
    h, w = 8, 8
    dates = ["2021-01-04", "2021-01-16", "2021-01-28", "2021-02-09"]
    vel = np.full((h, w), -10.5, dtype=np.float32)
    std = np.full((h, w), 1.5, dtype=np.float32)
    tcoh = np.full((h, w), 0.9, dtype=np.float32)
    valid = np.ones((h, w), dtype=bool)
    valid[0, 0] = False
    ts_m = np.zeros((4, h, w), dtype=np.float32)
    ts_m[1] = -0.0025  # -2.5 mm -> -25 tenths of mm
    ts_m[2] = np.nan  # missing epoch stays None
    ts_m[3] = -0.0050  # -5.0 mm -> -50 tenths of mm
    lon_c, lat_c = np.meshgrid(np.linspace(72.51, 72.58, w), np.linspace(23.08, 23.01, h))

    cells = _MOD.extract_grid_history_cells(
        vel=vel,
        std=std,
        tcoh=tcoh,
        valid=valid,
        ts_m=ts_m,
        dates=dates,
        lon_centers=lon_c,
        lat_centers=lat_c,
        block_size_px=4,
        min_valid_px=10,
    )
    assert len(cells) == 4
    first = cells[0]
    assert len(first) == 13
    assert first[2] == 15  # 16 - 1 masked pixel
    assert first[12] == [0, -25, None, -50]
