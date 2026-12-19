"""Unit tests for MOD-09 (geotiff export, cost-quality plots, and X1/X2 overlays)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from dhara_drishti.mapping import (
    HAS_MATPLOTLIB,
    HAS_PYPROJ,
    HAS_RASTERIO,
    HYDROMET_CONTEXT_CAVEAT,
    INFRA_PROXIMITY_CAVEAT,
    CGWBWellObservation,
    CorridorPolyline,
    HotspotFeatureSummary,
    MappingError,
    aggregate_hydromet_context,
    compute_infrastructure_proximity_screening,
    compute_pareto_frontier_ids,
    export_deformation_geotiffs,
    get_validation_disclaimer,
    normalize_eval_record,
    overlay_cgwb_groundwater,
    overlay_nisar_spatial_check,
    point_to_segment_distance_m,
    read_geotiff_with_tags,
    render_city_deformation_figure,
    render_cost_quality_figure,
    render_multi_city_comparison_grid,
)

REQUIRE_GEO = pytest.mark.skipif(
    not (HAS_RASTERIO and HAS_PYPROJ),
    reason="Requires optional [geo] extras (rasterio, pyproj) not in minimal requirements-cpu.lock",
)
REQUIRE_PLOT = pytest.mark.skipif(
    not HAS_MATPLOTLIB,
    reason="Requires optional matplotlib package not in minimal requirements-cpu.lock",
)
REQUIRE_GEO_AND_PLOT = pytest.mark.skipif(
    not (HAS_RASTERIO and HAS_PYPROJ and HAS_MATPLOTLIB),
    reason="Requires optional [geo] + matplotlib packages not in minimal requirements-cpu.lock",
)


def _synthetic_city(
    city_id: str = "delhi_ncr",
    utm_epsg: int = 32643,
    aoi_bounds: tuple[float, float, float, float] = (77.00, 28.45, 77.12, 28.57),
) -> SimpleNamespace:
    return SimpleNamespace(
        city_id=city_id,
        utm_epsg=utm_epsg,
        aoi_bounds=aoi_bounds,
        reference_latlon=(28.51, 77.06),
    )


def _synthetic_product(
    *,
    city_id: str = "delhi_ncr",
    experiment_id: str = "B0",
    crs_epsg: int | None = 32643,
    shape: tuple[int, int] = (32, 32),
    geometry: str = "LOS",
    metadata: dict | None = None,
    all_masked: bool = False,
    transform: tuple[float, ...] | None = None,
) -> SimpleNamespace:
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    # Synthetic subsidence bowl (negative LOS mm/yr) labeled strictly synthetic for testing.
    bowl = -35.0 * np.exp(-(((yy - h * 0.5) ** 2 + (xx - w * 0.5) ** 2) / (2.0 * 4.5**2)))
    vel = bowl.astype(np.float32)
    vel_std = np.full((h, w), 1.4, dtype=np.float32)
    coh = np.full((h, w), 0.78, dtype=np.float32)
    mask = np.ones((h, w), dtype=bool)

    if all_masked:
        mask[:] = False
    else:
        mask[:3, :3] = False
        vel[:3, :3] = np.nan

    return SimpleNamespace(
        run_id=f"{city_id}_{experiment_id}_001",
        city_id=city_id,
        experiment_id=experiment_id,
        config_hash="abc123def4567890",
        geometry=geometry,
        units="mm/yr",
        wavelength_m=0.05546576,
        epoch_dates=(date(2023, 1, 10), date(2023, 6, 15), date(2024, 1, 17)),
        reference_rc=(2, 16),
        velocity_los_mmyr=vel,
        velocity_std_mmyr=vel_std,
        temporal_coherence=coh,
        quality_mask=mask,
        displacement_los_mm=np.zeros((3, h, w), dtype=np.float32),
        crs_epsg=crs_epsg,
        transform=transform,
        reference_latlon=(28.51, 77.06),
        metadata=metadata or {"synthetic_fixture": True},
    )


@REQUIRE_GEO
def test_export_geotiffs_preserves_crs_nodata_and_tags(tmp_path: Path) -> None:
    city = _synthetic_city()
    product = _synthetic_product()
    out_dir = tmp_path / "maps_b0"

    bundle = export_deformation_geotiffs(product, out_dir, city=city, evaluation_grade="C")

    assert bundle.velocity_geotiff.exists()
    assert bundle.velocity_std_geotiff.exists()
    assert bundle.quality_mask_geotiff.exists()
    assert (
        bundle.temporal_coherence_geotiff is not None and bundle.temporal_coherence_geotiff.exists()
    )
    assert bundle.manifest_json.exists()
    assert bundle.crs_epsg == 32643
    assert bundle.geometry == "LOS"
    assert bundle.valid_pixel_count == 32 * 32 - 9
    assert bundle.retained_output_bytes > 0

    vel_arr, vel_tags, vel_prof = read_geotiff_with_tags(bundle.velocity_geotiff)
    assert vel_prof["crs"].to_epsg() == 32643
    assert np.isnan(vel_arr[0, 0])
    assert np.isfinite(vel_arr[16, 16])
    assert vel_tags["GEOMETRY_MODE"] == "LOS"
    assert vel_tags["UNITS"] == "mm/yr"
    assert vel_tags["VALIDATION_GRADE"] == "C"
    assert "not absolute accuracy" in vel_tags["VALIDATION_DISCLAIMER"]
    assert vel_tags["CONFIG_HASH"] == "abc123def4567890"
    assert vel_tags["EPOCH_START"] == "2023-01-10"
    assert vel_tags["EPOCH_END"] == "2024-01-17"

    mask_arr, _, _ = read_geotiff_with_tags(bundle.quality_mask_geotiff)
    assert mask_arr[0, 0] == 0
    assert mask_arr[16, 16] == 1

    manifest_data = json.loads(bundle.manifest_json.read_text(encoding="utf-8"))
    assert manifest_data["summary_stats"]["velocity_min_mmyr"] < -30.0


@REQUIRE_GEO
def test_export_geotiffs_rejects_invalid_inputs(tmp_path: Path) -> None:
    city = _synthetic_city()

    # Missing CRS
    with pytest.raises(MappingError, match="Missing CRS"):
        export_deformation_geotiffs(
            _synthetic_product(crs_epsg=None),
            tmp_path / "no_crs",
            city=SimpleNamespace(city_id="delhi_ncr", aoi_bounds=city.aoi_bounds),
        )

    # Geographic non-projected CRS rejected
    with pytest.raises(MappingError, match="not a projected metric CRS"):
        export_deformation_geotiffs(
            _synthetic_product(crs_epsg=4326),
            tmp_path / "epsg4326",
            city=SimpleNamespace(city_id="x", aoi_bounds=city.aoi_bounds),
        )

    # Empty valid pixel mask rejected
    with pytest.raises(MappingError, match="0 valid finite velocity pixels"):
        export_deformation_geotiffs(
            _synthetic_product(all_masked=True), tmp_path / "empty_mask", city=city
        )

    # Shape mismatch rejected
    bad_shape = _synthetic_product()
    bad_shape.velocity_std_mmyr = np.ones((16, 16), dtype=np.float32)
    with pytest.raises(MappingError, match="Shape mismatch"):
        export_deformation_geotiffs(bad_shape, tmp_path / "bad_shape", city=city)

    # Silent VERTICAL relabeling rejected without dual_track_decomposed=True
    with pytest.raises(MappingError, match="VERTICAL"):
        export_deformation_geotiffs(
            _synthetic_product(geometry="VERTICAL", metadata={}),
            tmp_path / "bad_vertical",
            city=city,
        )


def test_pareto_and_paired_eval_normalization_pure_cpu() -> None:
    grade, disc = get_validation_disclaimer("C")
    assert grade == "C"
    assert "not absolute accuracy" in disc

    records = [
        normalize_eval_record(
            {
                "experiment_id": "B0",
                "city_id": "delhi_ncr",
                "gate_verdict": "BASELINE",
                "computational_cost": {"compute_wall_sec": 1200.0, "download_time_sec": 180.0},
            }
        ),
        normalize_eval_record(
            {
                "experiment_id": "EXP-01",
                "city_id": "delhi_ncr",
                "gate_verdict": "PASS",
                "computational_cost": {"compute_wall_sec": 520.0},
                "output_quality_vs_b0": {
                    "rmse_mmyr": 1.6,
                    "bias_mmyr": -0.2,
                    "valid_pixel_retention_pct": 93.0,
                },
            }
        ),
        normalize_eval_record(
            {
                "experiment_id": "EXP-02",
                "city_id": "delhi_ncr",
                "gate_verdict": "FAIL",
                "computational_cost": {"compute_wall_sec": 650.0},
                "output_quality_vs_b0": {
                    "rmse_mmyr": 4.9,
                    "bias_mmyr": 1.1,
                    "valid_pixel_retention_pct": 72.0,
                },
            }
        ),
    ]
    pareto_ids = compute_pareto_frontier_ids(records)
    assert pareto_ids == {"B0", "EXP-01"}

    with pytest.raises(MappingError, match="paired cost-quality"):
        normalize_eval_record(
            {
                "experiment_id": "EXP-BAD",
                "city_id": "delhi_ncr",
                "gate_verdict": "PASS",
                "computational_cost": {"compute_wall_sec": 300.0},
            }
        )


@REQUIRE_PLOT
def test_render_cost_quality_figure_and_pareto(tmp_path: Path) -> None:
    eval_records = [
        {
            "experiment_id": "B0",
            "city_id": "delhi_ncr",
            "cache_state": "cold",
            "gate_verdict": "BASELINE",
            "validation_grade": "C",
            "computational_cost": {
                "compute_wall_sec": 1200.0,
                "download_time_sec": 180.0,
                "peak_rss_gb": 8.4,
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
                "compute_wall_sec": 520.0,
                "download_time_sec": 180.0,
                "peak_rss_gb": 5.1,
            },
            "output_quality_vs_b0": {
                "rmse_mmyr": 1.6,
                "bias_mmyr": -0.2,
                "valid_pixel_retention_pct": 93.0,
            },
        },
        {
            "experiment_id": "EXP-02",
            "city_id": "delhi_ncr",
            "cache_state": "warm_coreg",
            "gate_verdict": "FAIL",
            "validation_grade": "C",
            "computational_cost": {
                "compute_wall_sec": 650.0,
                "download_time_sec": 0.0,
                "peak_rss_gb": 5.5,
            },
            "output_quality_vs_b0": {
                "rmse_mmyr": 4.9,
                "bias_mmyr": 1.1,
                "valid_pixel_retention_pct": 72.0,
            },
        },
    ]

    fig_path = render_cost_quality_figure(eval_records, tmp_path / "cost_quality.png")
    assert fig_path.exists() and fig_path.stat().st_size > 1000

    from dhara_drishti.mapping import normalize_eval_record

    pareto_ids = compute_pareto_frontier_ids([normalize_eval_record(r) for r in eval_records])
    assert "B0" in pareto_ids
    assert "EXP-01" in pareto_ids
    assert "EXP-02" not in pareto_ids  # Dominated by EXP-01 (higher cost AND higher RMSE)

    # Reject unpaired cost-only candidate report
    unpaired = [
        {
            "experiment_id": "EXP-BAD",
            "city_id": "delhi_ncr",
            "gate_verdict": "PASS",
            "computational_cost": {"compute_wall_sec": 300.0},
        }
    ]
    with pytest.raises(MappingError, match="paired cost-quality"):
        render_cost_quality_figure(unpaired, tmp_path / "bad.png")


@REQUIRE_PLOT
def test_render_city_and_multi_city_figures(tmp_path: Path) -> None:
    p_delhi = _synthetic_product(city_id="delhi_ncr", crs_epsg=32643)
    p_ahm = _synthetic_product(city_id="ahmedabad", crs_epsg=32643)
    p_kol = _synthetic_product(city_id="kolkata", crs_epsg=32645)

    city_fig = render_city_deformation_figure(
        p_delhi,
        tmp_path / "delhi_map.png",
        stage_metrics={"prep_coreg": 120.0, "ifg_coh": 85.0, "unwrap": 310.0, "inversion": 45.0},
        evaluation_grade="C",
    )
    assert city_fig.exists() and city_fig.stat().st_size > 1000

    grid_fig = render_multi_city_comparison_grid(
        [
            {
                "product": p_delhi,
                "validation_grade": "C",
                "rmse_mmyr": 0.0,
                "compute_ratio_vs_b0": 1.0,
            },
            {
                "product": p_ahm,
                "validation_grade": "C",
                "rmse_mmyr": 1.4,
                "compute_ratio_vs_b0": 0.45,
            },
            {
                "product": p_kol,
                "validation_grade": "C",
                "rmse_mmyr": 2.1,
                "compute_ratio_vs_b0": 0.50,
            },
        ],
        tmp_path / "multi_city.png",
    )
    assert grid_fig.exists() and grid_fig.stat().st_size > 1000


@REQUIRE_GEO_AND_PLOT
def test_optional_x1_nisar_and_x2_cgwb_overlays(tmp_path: Path) -> None:
    import rasterio
    from rasterio.transform import from_bounds

    city = _synthetic_city()
    product = _synthetic_product(shape=(40, 40))
    bundle = export_deformation_geotiffs(product, tmp_path / "maps", city=city)

    # Create synthetic coarser 80m NISAR raster covering the same UTM box
    with rasterio.open(bundle.velocity_geotiff) as src:
        left, bottom, right, top = src.bounds

    nisar_h, nisar_w = 20, 20
    yy, xx = np.mgrid[0:nisar_h, 0:nisar_w]
    nisar_arr = (-0.03 * np.exp(-(((yy - 10) ** 2 + (xx - 10) ** 2) / (2.0 * 2.5**2)))).astype(
        np.float32
    )
    nisar_arr[:2, :2] = np.nan
    nisar_tif = tmp_path / "synthetic_nisar_gunw.tif"
    with rasterio.open(
        nisar_tif,
        "w",
        driver="GTiff",
        height=nisar_h,
        width=nisar_w,
        count=1,
        dtype="float32",
        crs="EPSG:32643",
        transform=from_bounds(left, bottom, right, top, nisar_w, nisar_h),
        nodata=float("nan"),
    ) as dst:
        dst.write(nisar_arr, 1)

    x1_res = overlay_nisar_spatial_check(bundle.velocity_geotiff, nisar_tif, tmp_path / "x1_out")
    assert x1_res.overlay_type == "X1_NISAR"
    assert x1_res.pearson_r is not None and x1_res.pearson_r > 0.85
    assert x1_res.figure_path is not None and x1_res.figure_path.exists()
    assert "does NOT represent multi-year subsidence velocity" in x1_res.caveat

    # Create synthetic CGWB wells inside city AOI (lon 77.00..77.12, lat 28.45..28.57)
    wells = [
        CGWBWellObservation("CGWB-01", 28.510, 77.060, trend_mbgl_per_yr=1.25),
        CGWBWellObservation("CGWB-02", 28.500, 77.050, trend_mbgl_per_yr=0.80),
        CGWBWellObservation("CGWB-03", 28.465, 77.020, trend_mbgl_per_yr=0.10),
        CGWBWellObservation("CGWB-04", 28.550, 77.105, trend_mbgl_per_yr=0.15),
    ]
    x2_res = overlay_cgwb_groundwater(
        bundle.velocity_geotiff, wells, tmp_path / "x2_out", sample_radius_m=800.0
    )
    assert x2_res.overlay_type == "X2_CGWB"
    assert x2_res.matched_count == 4
    assert x2_res.pearson_r is not None and x2_res.pearson_r < -0.5  # Deeper water -> negative LOS
    assert x2_res.figure_path is not None and x2_res.figure_path.exists()
    assert "attribution context only" in x2_res.caveat

    # Verify out-of-bounds well list fails loudly
    with pytest.raises(MappingError, match="No CGWB wells fell on valid finite InSAR pixels"):
        overlay_cgwb_groundwater(
            bundle.velocity_geotiff,
            [CGWBWellObservation("FAR-01", 10.0, 75.0, trend_mbgl_per_yr=0.5)],
            tmp_path / "x2_bad",
        )


@REQUIRE_GEO
def test_geotiff_overwrite_guard_and_validation_grades(tmp_path: Path) -> None:
    city = _synthetic_city()
    product = _synthetic_product()
    out_dir = tmp_path / "grade_a"

    bundle = export_deformation_geotiffs(
        product, out_dir, city=city, evaluation_grade="A", overwrite=False
    )
    _, tags, _ = read_geotiff_with_tags(bundle.velocity_geotiff)
    assert tags["VALIDATION_GRADE"] == "A"
    assert "Grade A (Direct Geodetic)" in tags["VALIDATION_DISCLAIMER"]

    with pytest.raises(MappingError, match="overwrite=False"):
        export_deformation_geotiffs(
            product, out_dir, city=city, evaluation_grade="A", overwrite=False
        )


@REQUIRE_GEO_AND_PLOT
def test_x1_nisar_rejects_disjoint_extent(tmp_path: Path) -> None:
    import rasterio
    from rasterio.transform import from_bounds

    city = _synthetic_city()
    product = _synthetic_product(shape=(24, 24))
    bundle = export_deformation_geotiffs(product, tmp_path / "maps_s1", city=city)

    disjoint_tif = tmp_path / "disjoint_nisar.tif"
    with rasterio.open(
        disjoint_tif,
        "w",
        driver="GTiff",
        height=16,
        width=16,
        count=1,
        dtype="float32",
        crs="EPSG:32643",
        transform=from_bounds(200000.0, 2000000.0, 210000.0, 2010000.0, 16, 16),
        nodata=float("nan"),
    ) as dst:
        dst.write(np.ones((16, 16), dtype=np.float32), 1)

    with pytest.raises(MappingError, match="Zero overlapping valid finite pixels"):
        overlay_nisar_spatial_check(bundle.velocity_geotiff, disjoint_tif, tmp_path / "x1_disjoint")


def test_select_nisar_subdataset_prefers_freq_a_unwrapped_and_rejects_unknown() -> None:
    from dhara_drishti.mapping.overlays import _select_nisar_subdataset

    chosen = _select_nisar_subdataset(
        [
            'HDF5:"sample.h5"://science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/coherenceMagnitude',
            'HDF5:"sample.h5"://science/LSAR/GUNW/grids/frequencyB/unwrappedInterferogram/HH/unwrappedPhase',
            'HDF5:"sample.h5"://science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase',
        ]
    )
    assert "frequencyA/unwrappedInterferogram/HH/unwrappedPhase" in chosen

    with pytest.raises(MappingError, match="Could not identify a NISAR unwrapped phase"):
        _select_nisar_subdataset(['HDF5:"sample.h5"://metadata/orbit'])


def test_point_to_segment_distance_m_and_proximity_screening() -> None:
    # Vertical north-south segment along 77.1000°E from 28.5000°N to 28.5200°N (~2.22 km)
    on_line_m = point_to_segment_distance_m(77.1000, 28.5100, 77.1000, 28.5000, 77.1000, 28.5200)
    assert on_line_m == pytest.approx(0.0, abs=1e-6)

    # ~0.002° east of segment at 28.51°N is ~195 m (< 250 m buffer)
    near_m = point_to_segment_distance_m(77.1020, 28.5100, 77.1000, 28.5000, 77.1000, 28.5200)
    assert 180.0 < near_m < 215.0

    corridors = [
        CorridorPolyline(
            corridor_id="metro-test",
            name="Test Metro Corridor",
            corridor_type="metro",
            network="Delhi Metro",
            segments_lonlat=(((77.1000, 28.5000), (77.1000, 28.5200)),),
        ),
        CorridorPolyline(
            corridor_id="rail-far",
            name="Far Trunk Rail",
            corridor_type="rail",
            network="IN-rails",
            segments_lonlat=(((77.2500, 28.5000), (77.2500, 28.5200)),),
        ),
    ]
    hotspots = [
        HotspotFeatureSummary(
            hotspot_id="NEG-01",
            class_name="subsidence_los",
            centroid_lonlat=(77.1020, 28.5100),
            median_vel_mmyr=-35.5,
            peak_vel_mmyr=-83.9,
            area_km2=1.2,
            boundary_lonlat=((77.1010, 28.5095), (77.1030, 28.5105)),
        ),
        HotspotFeatureSummary(
            hotspot_id="POS-01",
            class_name="uplift_los",
            centroid_lonlat=(77.1800, 28.5100),
            median_vel_mmyr=14.2,
            peak_vel_mmyr=20.4,
            area_km2=0.5,
        ),
    ]
    res = compute_infrastructure_proximity_screening(
        corridors, hotspots, buffer_thresholds_m=(250.0, 1000.0)
    )
    assert res["overlay_type"] == "X2_INFRA_PROXIMITY"
    assert res["caveat"] == INFRA_PROXIMITY_CAVEAT
    assert res["summary_counts_by_threshold_m"]["250"]["subsidence_los"] == 1
    assert res["summary_counts_by_threshold_m"]["250"]["uplift_los"] == 0
    neg_rec = next(h for h in res["hotspots"] if h["hotspot_id"] == "NEG-01")
    assert neg_rec["nearest_corridor_id"] == "metro-test"
    assert neg_rec["within_thresholds_m"]["250"] is True

    with pytest.raises(MappingError, match="CorridorPolyline"):
        compute_infrastructure_proximity_screening([], hotspots)
    with pytest.raises(MappingError, match="positive distances"):
        compute_infrastructure_proximity_screening(corridors, hotspots, buffer_thresholds_m=(0.0,))


def test_aggregate_hydromet_context_and_validation() -> None:
    dates = ["2021-01-03", "2021-01-15", "2021-07-10", "2021-07-11", "2021-10-20"]
    precip = [0.0, 2.5, 42.0, 15.0, 1.0]
    epochs = ["2021-01-03", "2021-07-20", "2021-11-01"]
    cum_los = [0.0, -5.2, -7.8]

    out = aggregate_hydromet_context(dates, precip, epochs, cum_los)
    assert out["overlay_type"] == "X2_HYDROMET_CONTEXT"
    assert out["total_precip_mm"] == pytest.approx(60.5, abs=1e-6)
    assert out["epoch_aligned"][1]["interval_precip_mm"] == pytest.approx(59.5, abs=1e-6)
    assert out["epoch_aligned"][2]["cumulative_precip_since_first_epoch_mm"] == pytest.approx(
        60.5, abs=1e-6
    )
    assert out["caveat"] == HYDROMET_CONTEXT_CAVEAT

    with pytest.raises(MappingError, match="Invalid precipitation"):
        aggregate_hydromet_context(["2021-01-03"], [-1.0], ["2021-01-03"])


def test_to_netcdf_nisar_uri_conversion() -> None:
    from dhara_drishti.mapping.overlays import _to_netcdf_nisar_uri

    quoted = 'HDF5:"/tmp/NISAR_L2.h5"://science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase'
    unquoted = "HDF5:/tmp/NISAR_L2.h5://science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase"
    expected = 'NETCDF:"/tmp/NISAR_L2.h5":/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase'

    assert _to_netcdf_nisar_uri(quoted) == expected
    assert _to_netcdf_nisar_uri(unquoted) == expected
    assert _to_netcdf_nisar_uri("velocity.tif") is None
