"""Unit and synthetic end-to-end tests for MOD-06 (dhara_drishti.deformation)."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from dhara_drishti.deformation import (
    SENTINEL1_C_BAND_WAVELENGTH_M,
    InversionError,
    build_mintpy_config_text,
    estimate_deformation,
    estimate_los_velocity,
    estimate_los_velocity_with_seasonality,
    evaluate_phase_closure,
    find_closure_triplets,
    invert_sbas_network,
    validate_reference_pixel,
)
from dhara_drishti.interferometry import (
    EpochMeta,
    NetworkConfig,
    PairNetwork,
    UnwrappedStackManifest,
    build_pair_network,
    run_interferometry_and_unwrap,
)


def _make_epochs(days: list[int]) -> list[EpochMeta]:
    t0 = date(2024, 1, 1)
    return [EpochMeta(f"E{i:02d}", t0 + timedelta(days=d)) for i, d in enumerate(days)]


def test_closure_triplets_clean_and_2pi_jump_detection() -> None:
    epochs = _make_epochs([0, 12, 24, 36])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    triplets = find_closure_triplets(net)
    assert len(triplets) == 2

    # Build consistent unwrapped pair differences from arbitrary epoch phases.
    rng = np.random.default_rng(11)
    epoch_phi = rng.normal(0.0, 2.0, size=(len(epochs), 8, 8))
    B = net.build_incidence_matrix()
    pair_phi = np.tensordot(B, epoch_phi, axes=(1, 0))

    clean = evaluate_phase_closure(pair_phi, net, triplet_tolerance_rad=0.2)
    assert clean.n_triplets == 2
    assert float(np.nanmax(clean.mean_abs_closure_rad)) < 1e-5
    assert not np.any(clean.closure_failure_mask)

    # Inject a 2*pi unwrapping error into edge 0 at pixels (2:4, 2:4).
    corrupted = pair_phi.copy()
    corrupted[0, 2:4, 2:4] += 2.0 * np.pi
    flagged = evaluate_phase_closure(corrupted, net, triplet_tolerance_rad=0.5)
    assert np.all(flagged.closure_failure_mask[2:4, 2:4])
    assert not np.any(flagged.closure_failure_mask[6:8, 6:8])


def test_validate_reference_pixel_and_nodata_preservation() -> None:
    mask = np.ones((6, 6), dtype=bool)
    mask[0, 0] = False
    with pytest.raises(InversionError, match="masked pixel"):
        validate_reference_pixel(mask, (0, 0))
    with pytest.raises(InversionError, match="out of bounds"):
        validate_reference_pixel(mask, (10, 0))

    coh = np.full((2, 6, 6), 0.7, dtype=np.float32)
    coh[:, 4, 5] = 0.98
    assert validate_reference_pixel(mask, None, coherence_stack=coh) == (4, 5)


def test_sbas_inversion_rejects_singular_and_preserves_nan() -> None:
    epochs = _make_epochs([0, 12, 24])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    bad_net = PairNetwork(
        strategy=net.strategy,
        epochs=net.epochs,
        edges=(net.edges[0],),
        connected_components=(("E00", "E01"), ("E02",)),
        matrix_rank=1,
        triangle_count=0,
    )
    manifest = UnwrappedStackManifest(
        pair_ids=(net.edges[0].pair_id,),
        epochs=net.epochs,
        network=bad_net,
        unwrapped_phase_rad=np.zeros((1, 4, 4), dtype=np.float32),
        coherence=np.ones((1, 4, 4), dtype=np.float32),
        connected_components=np.ones((1, 4, 4), dtype=np.int32),
        valid_mask=np.ones((4, 4), dtype=bool),
        unwrapper_backend="poisson_dct_synthetic",
    )
    with pytest.raises(InversionError, match="Rank-deficient"):
        invert_sbas_network(manifest, reference_rc=(0, 0))


def test_velocity_formal_std_error_and_2_epoch_nan() -> None:
    # Two epochs -> valid velocity, NaN std error (dof=0, never invented zero!).
    d2 = np.zeros((2, 3, 3), dtype=np.float32)
    d2[1, :, :] = -20.0
    v2, se2 = estimate_los_velocity(
        d2, (date(2024, 1, 1), date(2025, 1, 1)), np.ones((3, 3), dtype=bool)
    )
    assert np.isfinite(v2).all()
    assert np.isnan(se2).all()

    # Exact linear rate over 4 epochs -> exact recovery and near-zero std error.
    dates4 = (date(2024, 1, 1), date(2024, 5, 1), date(2024, 9, 1), date(2025, 1, 1))
    t_yr = np.array([(d - dates4[0]).days / 365.25 for d in dates4])
    rate = -42.5  # mm/yr LOS
    d4 = np.broadcast_to((rate * t_yr)[:, None, None], (4, 3, 3)).copy()
    mask4 = np.ones((3, 3), dtype=bool)
    mask4[0, 0] = False  # Verify masked pixels stay NaN, not 0.0!
    v4, se4 = estimate_los_velocity(d4, dates4, mask4)
    assert np.isnan(v4[0, 0]) and np.isnan(se4[0, 0])
    assert float(v4[1, 1]) == pytest.approx(rate, abs=1e-4)
    assert float(se4[1, 1]) < 1e-4


def test_end_to_end_synthetic_slc_to_los_subsidence_velocity(tmp_path: Path) -> None:
    """Synthetic forward test: `-35 mm/yr` LOS bowl -> MOD-05 -> MOD-06 recovers `-35 mm/yr`."""
    epochs = _make_epochs([0, 36, 72, 108, 144, 180, 216, 252, 288, 360])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=72))

    # Build synthetic deformation field (mm/yr, negative = subsidence away from radar).
    yy, xx = np.mgrid[0:32, 0:32]
    true_vel_mmyr = -35.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2 * 5.0**2))
    # Reference zone (0, 0) has ~0 mm/yr deformation.
    true_vel_rel = true_vel_mmyr - true_vel_mmyr[0, 0]

    # Convert LOS displacement to radar range phase: phi = -(4*pi/lambda) * d_LOS_m.
    rng = np.random.default_rng(123)
    speckle = rng.uniform(-np.pi, np.pi, size=(32, 32))
    wavelength = SENTINEL1_C_BAND_WAVELENGTH_M

    slc_layers = []
    t0 = epochs[0].acquisition_date
    for ep in epochs:
        t_yr = (ep.acquisition_date - t0).days / 365.25
        d_los_m = (true_vel_rel * t_yr) / 1000.0
        radar_phase = -(4.0 * np.pi / wavelength) * d_los_m
        slc_layers.append(np.exp(1j * (speckle + radar_phase)))
    slc_cube = np.stack(slc_layers, axis=0)

    # Mask top-right 3x3 water patch as NaN/water to check strict NoData propagation.
    water_mask = np.zeros((32, 32), dtype=bool)
    water_mask[0:3, 29:32] = True

    cfg = {
        "run_id": "DELHI_SYNTH_B0",
        "city_id": "delhi_ncr_synth",
        "experiment_id": "B0",
        "config_hash": "deadbeef",
        "city": {
            "city_id": "delhi_ncr_synth",
            "utm_epsg": 32643,
            "reference_rc": [0, 0],
            "reference_latlon": [28.55, 77.15],
        },
        "pipeline": {
            "unwrapper": "poisson_dct_synthetic",
            "multilook_looks": (1, 1),
            "pre_unwrap_coherence_min": 0.4,
            "coherence_window": (3, 3),
            "min_temporal_coherence": 0.8,
            "wavelength_m": wavelength,
            "coherence_weights": True,
        },
    }

    unwrapped = run_interferometry_and_unwrap(
        stack={"slc_cube": slc_cube, "water_mask": water_mask},
        network=net,
        config=cfg,
        work_dir=tmp_path / "mod05",
    )
    product = estimate_deformation(unwrapped, config=cfg, work_dir=tmp_path / "mod06")

    assert product.geometry == "LOS"
    assert product.units == "mm/yr"
    assert product.crs_epsg == 32643
    assert np.all(np.isnan(product.velocity_los_mmyr[0:3, 29:32]))  # NoData preserved!
    assert float(product.velocity_los_mmyr[0, 0]) == pytest.approx(0.0, abs=1e-4)
    # Center of synthetic subsidence bowl matches -35.0 mm/yr closely.
    assert float(product.velocity_los_mmyr[16, 16]) == pytest.approx(-35.0, abs=1.5)
    assert float(np.nanmedian(product.temporal_coherence[product.quality_mask])) > 0.99

    summary = json.loads(product.artifact_paths["summary_json"].read_text(encoding="utf-8"))
    assert summary["geometry"] == "LOS"
    assert summary["phase_sign_convention"] == "positive_los_toward_satellite_negative_subsidence"


def test_build_mintpy_config_text_and_zero_pixel_mask_error(tmp_path: Path) -> None:
    cfg_txt = build_mintpy_config_text(
        tmp_path,
        coreg_dir=tmp_path / "tops_stack",
        reference_latlon=(28.581, 77.091),
        min_temporal_coherence=0.6,
        utm_epsg=32643,
    )
    assert "mintpy.load.processor        = isce" in cfg_txt
    assert "mintpy.load.baselineDir" in cfg_txt
    assert "hgt.rdr.full" in cfg_txt
    assert "28.581000, 77.091000" in cfg_txt
    assert "mintpy.troposphericDelay.method    = no" in cfg_txt
    assert "mintpy.plot                  = no" in cfg_txt
    assert "mintpy.load.lookupYFile" in cfg_txt
    assert "EPSG:32643" in cfg_txt

    geom_dir = tmp_path / "tops_stack" / "merged" / "geom_reference"
    geom_dir.mkdir(parents=True)
    for stem in ("hgt", "lat", "lon", "los"):
        (geom_dir / f"{stem}.rdr").write_bytes(b"ml")
    cfg_ml = build_mintpy_config_text(tmp_path, coreg_dir=tmp_path / "tops_stack", utm_epsg=32643)
    assert "hgt.rdr\n" in cfg_ml and "hgt.rdr.full" not in cfg_ml


def test_ensure_matching_mintpy_geometry_resamples_for_custom_multilook(tmp_path: Path) -> None:
    import importlib.util

    if importlib.util.find_spec("rasterio") is None:
        pytest.skip("Optional rasterio dependency not installed")

    from dhara_drishti.deformation.velocity import (
        _ensure_matching_mintpy_geometry,
        _parse_isce_xml_dims,
    )

    unw_dir = tmp_path / "unw"
    pdir = unw_dir / "interferograms" / "20210103_20210115"
    pdir.mkdir(parents=True)
    (pdir / "filt_fine.unw").write_bytes(b"\x00" * (4 * 6 * 4))
    (pdir / "filt_fine.unw.xml").write_text(
        '<imageFile><property name="width"><value>6</value></property>'
        '<property name="length"><value>4</value></property></imageFile>\n',
        encoding="utf-8",
    )

    geom_dir = tmp_path / "geom_reference"
    geom_dir.mkdir(parents=True)
    # Existing .rdr is 12x8 (mismatch against 6x4 target), .rdr.full is 24x16
    (geom_dir / "hgt.rdr").write_bytes(b"\x00")
    (geom_dir / "hgt.rdr.xml").write_text(
        '<imageFile><property name="width"><value>12</value></property>'
        '<property name="length"><value>8</value></property></imageFile>\n',
        encoding="utf-8",
    )

    for stem, nbands in (("hgt", 1), ("lat", 1), ("lon", 1), ("los", 2)):
        arr = np.ones((nbands, 16, 24), dtype="<f4") * (2.0 if nbands == 2 else 1.0)
        bin_path = geom_dir / f"{stem}.rdr.full"
        arr.tofile(bin_path)
        (geom_dir / f"{stem}.rdr.full.xml").write_text(
            "<imageFile>\n"
            '  <property name="width"><value>24</value></property>\n'
            '  <property name="length"><value>16</value></property>\n'
            f'  <property name="number_bands"><value>{nbands}</value></property>\n'
            '  <property name="data_type"><value>FLOAT</value></property>\n'
            '  <property name="scheme"><value>BSQ</value></property>\n'
            '  <property name="byte_order"><value>l</value></property>\n'
            f'  <property name="file_name"><value>{bin_path.name}</value></property>\n'
            "</imageFile>\n",
            encoding="utf-8",
        )

    matched = _ensure_matching_mintpy_geometry(unw_dir, geom_dir, tmp_path / "def")
    assert matched == tmp_path / "def" / "geom_matched"
    assert _parse_isce_xml_dims(matched / "hgt.rdr.xml") == (6, 4)
    los_data = np.fromfile(matched / "los.rdr", dtype="<f4")
    assert los_data.shape == (2 * 4 * 6,)
    assert np.allclose(los_data, 2.0)


def test_disk_mintpy_bridge_executes_and_validates_utm_outputs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import subprocess

    import dhara_drishti.deformation.velocity as vel_mod

    epochs = _make_epochs([0, 12, 24, 36])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    unw_dir = tmp_path / "interferometry"
    unw_dir.mkdir()
    (unw_dir / "unwrapped_stack_manifest.json").write_text(
        json.dumps(
            {
                "coreg_dir": str(tmp_path / "tops_stack"),
                "geom_reference_dir": str(tmp_path / "geom"),
            }
        ),
        encoding="utf-8",
    )
    unwrapped = UnwrappedStackManifest(
        pair_ids=tuple(e.pair_id for e in net.edges),
        epochs=net.epochs,
        network=net,
        unwrapped_phase_rad=None,
        coherence=None,
        connected_components=None,
        valid_mask=None,
        unwrapper_backend="snaphu",
        unwrapped_dir=unw_dir,
    )

    monkeypatch.setattr(
        vel_mod.shutil,
        "which",
        lambda tool: f"/usr/bin/{tool}" if tool == "smallbaselineApp.py" else None,
    )

    def _fake_mintpy(cmd, cwd=None, capture_output=True, text=True, check=False):  # type: ignore[no-untyped-def]
        geo = Path(cwd) / "geo"
        geo.mkdir(exist_ok=True)
        vel = np.full((6, 6), -18.0, dtype=np.float32)
        std = np.full((6, 6), 1.2, dtype=np.float32)
        coh = np.full((6, 6), 0.92, dtype=np.float32)
        qmask = np.ones((6, 6), dtype=bool)
        np.savez_compressed(
            geo / "geo_products.npz",
            velocity_los_mmyr=vel,
            velocity_std_mmyr=std,
            temporal_coherence=coh,
            quality_mask=qmask,
        )
        (geo / "geo_metadata.json").write_text(
            json.dumps(
                {"crs_epsg": 32643, "transform": [25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0]}
            ),
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(vel_mod.subprocess, "run", _fake_mintpy)
    cfg = {
        "run_id": "MINTPY_B0",
        "experiment_id": "B0",
        "config_hash": "hash123",
        "city": {"city_id": "delhi_ncr", "utm_epsg": 32643, "reference_latlon": [28.55, 77.10]},
        "pipeline": {"min_temporal_coherence": 0.5},
    }
    product = estimate_deformation(unwrapped, config=cfg, work_dir=tmp_path / "deformation")
    assert product.geometry == "LOS"
    assert product.units == "mm/yr"
    assert product.crs_epsg == 32643
    assert product.transform == (25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0)
    assert product.artifact_paths["summary_json"].is_file()
    assert product.artifact_paths["mintpy_cfg"].is_file()

    # Missing smallbaselineApp.py fails loudly.
    monkeypatch.setattr(vel_mod.shutil, "which", lambda tool: None)
    with pytest.raises(InversionError, match="smallbaselineApp.py"):
        estimate_deformation(unwrapped, config=cfg, work_dir=tmp_path / "deformation_fail")


def test_seasonal_harmonic_velocity_separates_groundwater_cycle() -> None:
    dates = tuple(date(2024, 1, 1) + timedelta(days=30 * i) for i in range(13))
    t_yr = np.array([(d - dates[0]).days / 365.25 for d in dates])
    true_rate = -25.0
    true_amp = 8.0
    signal = true_rate * t_yr + true_amp * np.sin(2.0 * np.pi * t_yr)
    disp = np.broadcast_to(signal[:, None, None], (len(dates), 4, 4)).copy()
    mask = np.ones((4, 4), dtype=bool)
    mask[0, 0] = False

    vel, amp, std = estimate_los_velocity_with_seasonality(disp, dates, mask)
    assert np.isnan(vel[0, 0])
    assert float(vel[2, 2]) == pytest.approx(true_rate, abs=1e-4)
    assert float(amp[2, 2]) == pytest.approx(true_amp, abs=1e-4)
    assert float(std[2, 2]) < 1e-4

    with pytest.raises(InversionError, match=">= 5 epochs"):
        estimate_los_velocity_with_seasonality(disp[:4], dates[:4], mask)


def test_mintpy_meter_to_millimeter_unit_scaling_and_warp_guard(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import subprocess

    import dhara_drishti.deformation.velocity as vel_mod

    geo_dir = tmp_path / "geo"
    geo_dir.mkdir()
    np.savez_compressed(
        geo_dir / "geo_products.npz",
        velocity_los_mmyr=np.full((4, 4), -0.025, dtype=np.float32),  # in m/yr
        velocity_std_mmyr=np.full((4, 4), 0.002, dtype=np.float32),
        temporal_coherence=np.full((4, 4), 0.9, dtype=np.float32),
        quality_mask=np.ones((4, 4), dtype=bool),
    )
    (geo_dir / "geo_metadata.json").write_text(
        json.dumps(
            {
                "unit": "m/year",
                "crs_epsg": 32643,
                "transform": [25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0],
            }
        ),
        encoding="utf-8",
    )
    scale, raw_unit = vel_mod._read_mintpy_unit_scale(geo_dir, tmp_path)
    assert scale == 1000.0 and raw_unit == "m/year"

    vel_arr, std_arr, _, _, crs_epsg, _ = vel_mod._read_geotiff_or_array(
        geo_dir, expected_crs_epsg=32643, unit_scale=scale
    )
    assert crs_epsg == 32643
    assert float(vel_arr[0, 0]) == pytest.approx(-25.0, abs=1e-4)
    assert float(std_arr[0, 0]) == pytest.approx(2.0, abs=1e-4)

    monkeypatch.setattr(
        vel_mod.shutil, "which", lambda tool: "/usr/bin/gdalwarp" if tool == "gdalwarp" else None
    )
    calls: list[list[str]] = []

    def _fake_warp(cmd, cwd=None, capture_output=True, text=True, check=False):  # type: ignore[no-untyped-def]
        calls.append(cmd)
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(vel_mod.subprocess, "run", _fake_warp)
    out = vel_mod._warp_raster_to_utm(geo_dir / "in.tif", geo_dir / "out.tif", 32643)
    assert out == geo_dir / "out.tif"
    assert "EPSG:32643" in calls[0]

    monkeypatch.setattr(vel_mod.shutil, "which", lambda tool: None)
    with pytest.raises(InversionError, match="gdalwarp"):
        vel_mod._warp_raster_to_utm(geo_dir / "in.tif", geo_dir / "out.tif", 32643)


def test_disk_mintpy_bridge_resumes_from_zero_ambiguity_quick_overview_plot_bug(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import subprocess

    import dhara_drishti.deformation.velocity as vel_mod

    epochs = _make_epochs([0, 12, 24])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    unw_dir = tmp_path / "interferometry"
    unw_dir.mkdir()
    (unw_dir / "unwrapped_stack_manifest.json").write_text(
        json.dumps(
            {
                "coreg_dir": str(tmp_path / "tops_stack"),
                "geom_reference_dir": str(tmp_path / "geom"),
            }
        ),
        encoding="utf-8",
    )
    unwrapped = UnwrappedStackManifest(
        pair_ids=tuple(e.pair_id for e in net.edges),
        epochs=net.epochs,
        network=net,
        unwrapped_phase_rad=None,
        coherence=None,
        connected_components=None,
        valid_mask=None,
        unwrapper_backend="snaphu",
        unwrapped_dir=unw_dir,
    )
    monkeypatch.setattr(
        vel_mod.shutil,
        "which",
        lambda tool: f"/usr/bin/{tool}" if tool == "smallbaselineApp.py" else None,
    )
    cmds: list[list[str]] = []

    def _fake_mintpy(cmd, cwd=None, capture_output=True, text=True, check=False):  # type: ignore[no-untyped-def]
        cmds.append(list(cmd))
        if len(cmds) == 1:
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=1,
                stdout="",
                stderr="plot_num_triplet_with_nonzero_integer_ambiguity\nValueError: `bins` must be positive, when an integer",
            )
        geo = Path(cwd) / "geo"
        geo.mkdir(exist_ok=True)
        np.savez_compressed(
            geo / "geo_products.npz",
            velocity_los_mmyr=np.full((4, 4), -10.0, dtype=np.float32),
            velocity_std_mmyr=np.full((4, 4), 0.5, dtype=np.float32),
            temporal_coherence=np.full((4, 4), 0.9, dtype=np.float32),
            quality_mask=np.ones((4, 4), dtype=bool),
        )
        (geo / "geo_metadata.json").write_text(
            json.dumps(
                {"crs_epsg": 32643, "transform": [25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0]}
            ),
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(vel_mod.subprocess, "run", _fake_mintpy)
    cfg = {
        "run_id": "MINTPY_RESUME",
        "experiment_id": "B0",
        "config_hash": "hash123",
        "city": {"city_id": "delhi_ncr", "utm_epsg": 32643},
        "pipeline": {"min_temporal_coherence": 0.5},
    }
    product = estimate_deformation(unwrapped, config=cfg, work_dir=tmp_path / "deformation")
    assert len(cmds) == 2
    assert cmds[1][-2:] == ["--start", "correct_unwrap_error"]
    assert product.crs_epsg == 32643
    manifest_path = product.artifact_paths["manifest_json"]
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["geometry"] == "LOS"
    assert manifest["units"] == "mm/yr"
    assert manifest["crs_epsg"] == 32643
    assert manifest["artifacts"]["arrays_npz"] == "deformation_products.npz"


def test_estimate_deformation_writes_manifest_and_utm_sidecars(tmp_path: Path) -> None:
    import importlib.util

    epochs = _make_epochs([0, 12, 24])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    unw = np.ones((len(net.edges), 4, 4), dtype=np.float32) * 0.25
    coh = np.full((len(net.edges), 4, 4), 0.9, dtype=np.float32)
    mask = np.ones((4, 4), dtype=bool)
    unwrapped = UnwrappedStackManifest(
        pair_ids=tuple(e.pair_id for e in net.edges),
        epochs=net.epochs,
        network=net,
        unwrapped_phase_rad=unw,
        coherence=coh,
        connected_components=np.ones((len(net.edges), 4, 4), dtype=np.int32),
        valid_mask=mask,
        unwrapper_backend="snaphu",
        crs_epsg=32643,
        transform=(25.0, 0.0, 700000.0, 0.0, -25.0, 3170000.0),
    )
    cfg = {
        "run_id": "SYNTH_MANIFEST",
        "experiment_id": "B0",
        "config_hash": "abc123",
        "city": {"city_id": "delhi_ncr", "utm_epsg": 32643},
        "pipeline": {"min_temporal_coherence": 0.5},
    }
    product = estimate_deformation(unwrapped, config=cfg, work_dir=tmp_path / "def_out")

    manifest_path = product.artifact_paths["manifest_json"]
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["module_id"] == "MOD-06"
    assert manifest["valid_pixel_count"] == 16
    assert "summary_json" in manifest["artifacts"]

    if importlib.util.find_spec("rasterio") is not None:
        import rasterio  # type: ignore

        for key in (
            "velocity_los_mmyr_tif",
            "velocity_std_mmyr_tif",
            "temporal_coherence_tif",
            "quality_mask_tif",
        ):
            tif_path = product.artifact_paths[key]
            assert tif_path.is_file(), f"Missing {key}"
            with rasterio.open(tif_path) as src:
                assert src.crs.to_epsg() == 32643
