"""Unit and synthetic CPU fixture tests for MOD-05 (dhara_drishti.interferometry)."""

from __future__ import annotations

import subprocess
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from dhara_drishti.interferometry import (
    EpochMeta,
    InterferogramError,
    NetworkConfig,
    PairNetworkError,
    UnwrappingError,
    apply_pre_unwrap_coherence_mask,
    build_isce2_ifg_command,
    build_pair_network,
    build_tops_stack_pair_commands,
    compute_complex_coherence,
    generate_interferograms_from_slc_cube,
    goldstein_filter_2d,
    multilook_complex,
    prepare_disk_pair_specs,
    resolve_tops_stack_script,
    run_interferometry_and_unwrap,
    save_pair_network_manifest,
    unwrap_phase_2d_poisson_synthetic,
    unwrap_raster_with_snaphu,
    unwrap_raster_with_tophu,
    validate_tops_stack_coreg_dir,
    wrap_phase,
)
from dhara_drishti.interferometry.ifg import isce_conjugate_cross_product
from dhara_drishti.interferometry.unwrap import (
    _build_unwrapper_command,
    _check_external_unwrapper,
    _run_external_unwrapper_cmd,
)


def _make_epochs(day_offsets: list[int], baselines: list[float] | None = None) -> list[EpochMeta]:
    start = date(2024, 1, 1)
    if baselines is None:
        baselines = [0.0 for _ in day_offsets]
    return [
        EpochMeta(
            epoch_id=f"EP_{idx:02d}",
            acquisition_date=start + timedelta(days=offset),
            perp_baseline_m=b,
        )
        for idx, (offset, b) in enumerate(zip(day_offsets, baselines))
    ]


class _FakeLedger:
    def __init__(self) -> None:
        self.stages: list[tuple[str, float, Path]] = []

    def record_stage(self, stage_name: str, wall_sec: float, work_dir: Path) -> None:
        self.stages.append((stage_name, wall_sec, work_dir))


def test_build_pair_network_dense_and_redundant_k() -> None:
    epochs = _make_epochs([0, 12, 24, 36, 48])
    dense = build_pair_network(
        epochs,
        NetworkConfig(strategy="dense_sbas", max_temporal_days=24, max_perp_baseline_m=100.0),
    )
    assert dense.is_connected
    assert dense.matrix_rank == 4
    assert len(dense.edges) == 7  # 4 step-1 + 3 step-2
    assert dense.triangle_count == 3

    red2 = build_pair_network(
        epochs,
        NetworkConfig(strategy="redundant_k", redundant_k=2, max_temporal_days=36),
    )
    assert red2.is_connected
    assert len(red2.edges) == 7


def test_build_pair_network_sparse_long_baseline() -> None:
    # Two annual cycles with short perpendicular baselines linking every epoch.
    epochs = _make_epochs([0, 12, 180, 192, 360, 372], baselines=[0.0, 1.0, 2.0, -1.0, 0.5, 1.5])
    net = build_pair_network(
        epochs,
        NetworkConfig(
            strategy="sparse_long_baseline",
            long_baseline_min_days=160,
            long_baseline_max_days=400,
            long_baseline_max_perp_m=5.0,
        ),
    )
    assert net.is_connected
    assert all(e.temporal_baseline_days >= 160 for e in net.edges)
    assert all(abs(e.perp_baseline_m) <= 5.0 for e in net.edges)


def test_build_pair_network_fails_loudly_on_gap_disconnection() -> None:
    # 72-day gap breaks max_temporal_days=24 connectivity.
    epochs = _make_epochs([0, 12, 24, 96, 108, 120])
    with pytest.raises(PairNetworkError, match="Disconnected pair network"):
        build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))


def test_build_pair_network_rejects_duplicates_and_small_stacks() -> None:
    with pytest.raises(PairNetworkError, match="At least 2"):
        build_pair_network(_make_epochs([0]), NetworkConfig())

    dup_dates = [
        EpochMeta("A", date(2024, 1, 1)),
        EpochMeta("B", date(2024, 1, 1)),
    ]
    with pytest.raises(PairNetworkError, match="Duplicate acquisition_date"):
        build_pair_network(dup_dates, NetworkConfig())


def test_coherence_multilook_and_empty_mask_rejection() -> None:
    rng = np.random.default_rng(42)
    amp = rng.uniform(1.0, 2.0, size=(16, 16))
    phase1 = rng.uniform(-np.pi, np.pi, size=(16, 16))
    yy, xx = np.mgrid[0:16, 0:16]
    ramp = 0.2 * yy + 0.1 * xx
    slc1 = amp * np.exp(1j * phase1)
    slc2 = amp * np.exp(1j * (phase1 + ramp))

    wrapped, coh = compute_complex_coherence(slc1, slc2, window_size=(3, 3))
    assert wrapped.shape == (16, 16)
    assert float(np.min(coh)) > 0.85

    ml = multilook_complex(coh, range_looks=2, azimuth_looks=4)
    assert ml.shape == (4, 8)

    with pytest.raises(InterferogramError, match="Multilook factors"):
        multilook_complex(coh, range_looks=0, azimuth_looks=1)

    with pytest.raises(InterferogramError, match="left 0 valid pixels"):
        apply_pre_unwrap_coherence_mask(np.full((4, 4), 0.1, dtype=np.float32), min_coherence=0.8)


def test_poisson_synthetic_unwrapper_and_mod05_pipeline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Build smooth synthetic Gaussian bowl spanning > 2*pi radians.
    yy, xx = np.mgrid[0:32, 0:32]
    true_phase = -8.5 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2 * 5.0**2))
    wrapped = wrap_phase(true_phase)
    unwrapped = unwrap_phase_2d_poisson_synthetic(wrapped)

    # Align arbitrary constant 2*pi*k offset on reference corner and check fidelity.
    diff = (unwrapped - unwrapped[0, 0]) - (true_phase - true_phase[0, 0])
    assert float(np.sqrt(np.mean(diff**2))) < 0.05

    # Full synthetic SLC cube -> generate IFGs -> MOD-05 run_interferometry_and_unwrap.
    epochs = _make_epochs([0, 12, 24, 36])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    rng = np.random.default_rng(7)
    speckle = rng.uniform(-np.pi, np.pi, size=(32, 32))
    slc_cube = np.stack(
        [np.exp(1j * (speckle + 0.35 * idx * true_phase)) for idx in range(len(epochs))],
        axis=0,
    )
    ledger = _FakeLedger()
    cfg = {
        "run_id": "SYNTH_RUN_01",
        "config_hash": "abc123",
        "pipeline": {
            "unwrapper": "poisson_dct_synthetic",
            "multilook_looks": (1, 1),
            "pre_unwrap_coherence_min": 0.4,
            "coherence_window": (3, 3),
        },
    }
    manifest = run_interferometry_and_unwrap(
        stack={"slc_cube": slc_cube},
        network=net,
        config=cfg,
        work_dir=tmp_path,
        ledger=ledger,
    )
    assert manifest.unwrapped_phase_rad is not None
    assert manifest.unwrapped_phase_rad.shape == (len(net.edges), 32, 32)
    assert [s[0] for s in ledger.stages] == ["interferogram_coherence", "filtering_unwrapping"]

    # Also test command builder and missing-binary fail-loudly semantics.
    cmd = build_isce2_ifg_command(
        tmp_path / "coreg", tmp_path / "ifg", net, multilook_looks=(10, 2)
    )
    assert "--num-pairs" in cmd and str(len(net.edges)) in cmd

    import dhara_drishti.interferometry.unwrap as unw_mod

    monkeypatch.setattr(unw_mod.shutil, "which", lambda _name: None)
    monkeypatch.setattr(unw_mod.importlib.util, "find_spec", lambda _name: None)
    monkeypatch.setattr(unw_mod, "resolve_tops_stack_script", lambda _name: None)
    with pytest.raises(UnwrappingError, match="unavailable"):
        _check_external_unwrapper("snaphu")


def test_external_unwrapper_subprocess_mock_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def _fake_run(*args, **kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(
            args=args[0], returncode=2, stdout="", stderr="OOM killed"
        )

    monkeypatch.setattr(subprocess, "run", _fake_run)
    with pytest.raises(UnwrappingError, match="OOM killed"):
        _run_external_unwrapper_cmd(["snaphu", "-f", "conf"], work_dir=tmp_path)


def test_generate_interferograms_shape_mismatch() -> None:
    epochs = _make_epochs([0, 12, 24])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    with pytest.raises(InterferogramError, match="does not match PairNetwork"):
        generate_interferograms_from_slc_cube(np.ones((2, 8, 8), dtype=np.complex64), net)


def test_save_pair_network_manifest_and_goldstein_filter(tmp_path: Path) -> None:
    epochs = _make_epochs([0, 12, 24, 36])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    json_path, csv_path = save_pair_network_manifest(net, tmp_path)
    assert json_path.exists() and csv_path.exists()
    csv_lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(csv_lines) == 1 + len(net.edges)

    yy, xx = np.mgrid[0:32, 0:32]
    clean = wrap_phase(0.25 * yy + 0.15 * xx)
    # alpha=0.0 is an exact pass-through.
    assert np.allclose(goldstein_filter_2d(clean, alpha=0.0), clean)
    # Noisy phase becomes smoother after Goldstein spectral weighting.
    rng = np.random.default_rng(9)
    noisy = wrap_phase(clean + rng.normal(0.0, 0.45, size=clean.shape))
    filtered = goldstein_filter_2d(noisy, alpha=0.6, patch_size=16)
    err_before = np.mean(np.abs(wrap_phase(noisy - clean)))
    err_after = np.mean(np.abs(wrap_phase(filtered - clean)))
    assert err_after < err_before


def test_disk_tops_stack_interferometry_and_unwrapping_mocked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    epochs = _make_epochs([0, 12, 24])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    coreg = tmp_path / "tops_stack"

    # Missing geom_reference fails loudly pre-flight.
    with pytest.raises(InterferogramError, match="Missing topsStack geom_reference"):
        validate_tops_stack_coreg_dir(coreg, net)

    for gname in ("lat", "lon", "hgt", "los"):
        for suffix in (".rdr.full", ".rdr.full.xml"):
            p = coreg / "merged" / "geom_reference" / f"{gname}{suffix}"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("geom")
    for ep in epochs:
        stamp = ep.acquisition_date.strftime("%Y%m%d")
        for suffix in (".slc.full", ".slc.full.xml"):
            p = coreg / "merged" / "SLC" / stamp / f"{stamp}{suffix}"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("slc")

    specs = prepare_disk_pair_specs(coreg, tmp_path / "unw_out", net)
    assert len(specs) == 3

    import dhara_drishti.interferometry.unwrap as unw_mod

    monkeypatch.setattr(unw_mod.shutil, "which", lambda tool: f"/usr/bin/{tool}")

    def _fake_subprocess(cmd, cwd=None, capture_output=True, text=True, timeout=3600, check=False):  # type: ignore[no-untyped-def]
        if "--unw" in cmd:
            unw_path = Path(cmd[cmd.index("--unw") + 1])
            cor_path = Path(cmd[cmd.index("--cor") + 1])
            conn_path = Path(cmd[cmd.index("--conncomp") + 1])
            int_path = Path(cmd[cmd.index("--int") + 1])
            for target in (int_path, cor_path, unw_path, conn_path):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"data")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(unw_mod.subprocess, "run", _fake_subprocess)
    cfg = {"run_id": "DISK_TEST", "pipeline": {"unwrapper": "tophu", "multilook_looks": (4, 2)}}
    manifest = run_interferometry_and_unwrap(
        stack={"coreg_dir": coreg, "epochs": epochs},
        network=net,
        config=cfg,
        work_dir=tmp_path / "unw_out",
    )
    assert manifest.unwrapper_backend == "tophu"
    assert manifest.unwrapped_phase_rad is None
    assert (tmp_path / "unw_out" / "unwrapped_stack_manifest.json").is_file()
    assert manifest.failed_pairs == ()


def test_conda_forge_tops_stack_script_resolution_and_pair_commands(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import dhara_drishti.interferometry.ifg as ifg_mod

    tops_dir = tmp_path / "share" / "isce2" / "topsStack"
    tops_dir.mkdir(parents=True)
    for script in ("generateIgram.py", "FilterAndCoherence.py", "unwrap.py"):
        (tops_dir / script).write_text("#!/usr/bin/env python\n")

    monkeypatch.setattr(ifg_mod.shutil, "which", lambda name: None)
    monkeypatch.setattr(ifg_mod.sys, "prefix", str(tmp_path))

    assert resolve_tops_stack_script("generateIgram.py") == tops_dir / "generateIgram.py"

    epochs = _make_epochs([0, 12])
    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    coreg = tmp_path / "coreg"
    for gname in ("lat", "lon", "hgt", "los"):
        for suffix in (".rdr.full", ".rdr.full.xml"):
            p = coreg / "merged" / "geom_reference" / f"{gname}{suffix}"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("geom")
    for ep in epochs:
        stamp = ep.acquisition_date.strftime("%Y%m%d")
        for suffix in (".slc.full", ".slc.full.xml"):
            p = coreg / "merged" / "SLC" / stamp / f"{stamp}{suffix}"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("slc")

    specs = prepare_disk_pair_specs(coreg, tmp_path / "unw", net)
    gen_cmd, filt_cmd = build_tops_stack_pair_commands(
        specs[0], multilook_looks=(8, 2), goldstein_alpha=0.5
    )
    assert gen_cmd[1].endswith("generateIgram.py")
    assert "-m" in gen_cmd and "-s" in gen_cmd and "-f" in gen_cmd
    assert filt_cmd[1].endswith("FilterAndCoherence.py")
    assert "-r" in filt_cmd and "8" in filt_cmd and "-z" in filt_cmd and "2" in filt_cmd

    snaphu_cmd = _build_unwrapper_command(
        str(tops_dir / "unwrap.py"), "snaphu", specs[0], (8, 2), 0.25
    )
    assert snaphu_cmd[1].endswith("unwrap.py")
    assert "-m" in snaphu_cmd and "snaphu" in snaphu_cmd


def test_tophu_python_api_sentinel_never_shells_python_m_tophu(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import dhara_drishti.interferometry.unwrap as unw_mod

    monkeypatch.setattr(unw_mod.shutil, "which", lambda _name: None)
    monkeypatch.setattr(
        unw_mod.importlib.util,
        "find_spec",
        lambda name: object() if name == "tophu" else None,
    )
    resolved = _check_external_unwrapper("tophu")
    assert resolved == "tophu_python_api"
    assert "python -m tophu" not in resolved


def test_snaphu_python_api_sentinel_never_shells_python_m_snaphu(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import dhara_drishti.interferometry.unwrap as unw_mod

    monkeypatch.setattr(unw_mod, "resolve_tops_stack_script", lambda _name: None)
    monkeypatch.setattr(unw_mod.shutil, "which", lambda _name: None)
    monkeypatch.setattr(
        unw_mod.importlib.util,
        "find_spec",
        lambda name: object() if name == "snaphu" else None,
    )
    resolved = _check_external_unwrapper("snaphu")
    assert resolved == "snaphu_python_api"
    assert "-m snaphu" not in resolved


def test_real_snaphu_and_tophu_geotiff_unwrap_when_installed(tmp_path: Path) -> None:
    import importlib.util

    if (
        importlib.util.find_spec("rasterio") is None
        or importlib.util.find_spec("snaphu") is None
        or importlib.util.find_spec("tophu") is None
    ):
        pytest.skip("Optional real unwrappers (rasterio/snaphu/tophu) not installed in minimal env")

    import rasterio
    from rasterio.transform import from_origin

    rows, cols = 96, 96
    yy, xx = np.mgrid[0:rows, 0:cols]
    true_phase = (-9.0 * np.exp(-(((yy - 48.0) ** 2 + (xx - 48.0) ** 2) / 300.0))).astype(
        np.float32
    )
    coh = np.full((rows, cols), 0.85, dtype=np.float32)
    igram = (coh * np.exp(1j * true_phase)).astype(np.complex64)

    int_path = tmp_path / "test.int"
    cor_path = tmp_path / "test.cor"
    transform = from_origin(700000.0, 3170000.0, 20.0, 20.0)
    with rasterio.open(
        int_path,
        "w",
        driver="GTiff",
        height=rows,
        width=cols,
        count=1,
        dtype="complex64",
        crs="EPSG:32643",
        transform=transform,
    ) as dst:
        dst.write(igram, 1)
    with rasterio.open(
        cor_path,
        "w",
        driver="GTiff",
        height=rows,
        width=cols,
        count=1,
        dtype="float32",
        crs="EPSG:32643",
        transform=transform,
    ) as dst:
        dst.write(coh, 1)

    unw_s, cc_s = unwrap_raster_with_snaphu(
        int_path, cor_path, tmp_path / "snaphu.unw", tmp_path / "snaphu.cc", multilook_looks=(4, 2)
    )
    unw_t, cc_t = unwrap_raster_with_tophu(
        int_path,
        cor_path,
        tmp_path / "tophu_icu.unw",
        tmp_path / "tophu_icu.cc",
        multilook_looks=(4, 2),
        callback="icu",
    )
    assert unw_s.is_file() and cc_s.is_file()
    assert unw_t.is_file() and cc_t.is_file()
    for p in (unw_s, unw_t):
        with rasterio.open(p) as src:
            arr = src.read(1).astype(np.float64)
            offset = np.median(arr[0:10, 0:10] - true_phase[0:10, 0:10])
            rmse = float(np.sqrt(np.mean((arr - offset - true_phase) ** 2)))
            assert rmse < 0.05


def test_isce_conjugate_cross_product_matches_mintpy_los_sign() -> None:
    """ISCE2 merged-SLC interferograms must produce +phase for subsidence so MintPy yields < 0 LOS."""
    rng = np.random.default_rng(11)
    phi0 = rng.uniform(-np.pi, np.pi, size=(16, 16))
    wavelength_m = 0.05546576
    # Subsidence moves ground away from radar (+d_range > 0); ISCE2 SLC carrier phase drops.
    delta_range_m = np.zeros((16, 16), dtype=np.float64)
    delta_range_m[4:12, 4:12] = 0.010  # 10 mm range increase (subsidence)
    phase_shift_rad = (4.0 * np.pi / wavelength_m) * delta_range_m

    ref_slc = np.exp(1j * phi0).astype(np.complex64)
    sec_slc = np.exp(1j * (phi0 - phase_shift_rad)).astype(np.complex64)
    igram = isce_conjugate_cross_product(ref_slc, sec_slc)
    wrapped = np.angle(igram)

    assert np.mean(wrapped[4:12, 4:12]) > 2.0
    disp_m = wrapped * (-wavelength_m / (4.0 * np.pi))
    assert float(np.mean(disp_m[4:12, 4:12])) == pytest.approx(-0.010, abs=1e-4)


def test_merged_slc_vrt_to_mod05_unwrap_end_to_end_when_installed(tmp_path: Path) -> None:
    import importlib.util

    if (
        importlib.util.find_spec("rasterio") is None
        or importlib.util.find_spec("snaphu") is None
        or importlib.util.find_spec("tophu") is None
    ):
        pytest.skip("Optional real unwrappers (rasterio/snaphu/tophu) not installed in minimal env")

    import rasterio

    coreg = tmp_path / "tops"
    geom_dir = coreg / "merged" / "geom_reference"
    geom_dir.mkdir(parents=True)
    for gname in ("lat", "lon", "hgt", "los"):
        for suffix in (".rdr.full", ".rdr.full.xml"):
            (geom_dir / f"{gname}{suffix}").write_text("geom")

    rows, cols = 128, 128
    yy, xx = np.mgrid[0:rows, 0:cols]
    # Simulate subsidence away from radar: positive ISCE2 delta_phase_rad -> negative MintPy LOS disp.
    true_phase = (6.0 * np.exp(-(((yy - 64.0) ** 2 + (xx - 64.0) ** 2) / 500.0))).astype(np.float32)
    rng = np.random.default_rng(7)
    slc1 = np.exp(1j * rng.uniform(-np.pi, np.pi, size=(rows, cols))).astype(np.complex64)
    slc2 = (slc1 * np.exp(-1j * true_phase)).astype(np.complex64)

    epochs = _make_epochs([0, 12])
    for ep, arr in zip(epochs, (slc1, slc2)):
        stamp = ep.acquisition_date.strftime("%Y%m%d")
        ep_dir = coreg / "merged" / "SLC" / stamp
        ep_dir.mkdir(parents=True)
        raw_path = ep_dir / f"{stamp}.slc.full"
        arr.tofile(raw_path)
        (ep_dir / f"{stamp}.slc.full.xml").write_text("<imageFile/>")
        vrt_path = ep_dir / f"{stamp}.slc.full.vrt"
        vrt_path.write_text(
            f'<VRTDataset rasterXSize="{cols}" rasterYSize="{rows}">'
            f'<VRTRasterBand dataType="CFloat32" band="1" subClass="VRTRawRasterBand">'
            f'<SourceFilename relativeToVRT="1">{stamp}.slc.full</SourceFilename>'
            f"<ImageOffset>0</ImageOffset><PixelOffset>8</PixelOffset>"
            f"<LineOffset>{cols * 8}</LineOffset>"
            f"</VRTRasterBand></VRTDataset>"
        )

    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=24))
    for backend in ("snaphu", "tophu"):
        manifest = run_interferometry_and_unwrap(
            stack={"coreg_dir": coreg, "epochs": epochs},
            network=net,
            config={
                "run_id": f"MERGED_{backend}",
                "pipeline": {
                    "unwrapper": backend,
                    "multilook_looks": (2, 2),
                    "tophu_callback": "icu",
                },
            },
            work_dir=tmp_path / f"out_{backend}",
        )
        assert manifest.failed_pairs == ()
        pair_dir = tmp_path / f"out_{backend}" / "interferograms" / net.edges[0].pair_id
        assert (pair_dir / "filt_fine.unw").is_file()
        assert (pair_dir / "filt_fine.unw.xml").is_file()
        assert (pair_dir / "filt_fine.cor.xml").is_file()
        assert (pair_dir / "filt_fine.unw.conncomp.xml").is_file()
        with rasterio.open(pair_dir / "filt_fine.unw") as src:
            assert src.driver == "ISCE"
            assert src.shape == (64, 64)
            arr = src.read(1).astype(np.float64)
            assert np.any(np.isfinite(arr))
            # Verify unwrapped phase retains exact ISCE2 subsidence sign (+center relative to border).
            assert float(arr[32, 32] - np.median(arr[0:6, 0:6])) > 4.5


def test_merged_slc_parallel_ifg_and_snaphu_workers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import importlib.util

    if importlib.util.find_spec("rasterio") is None or importlib.util.find_spec("snaphu") is None:
        pytest.skip("Optional rasterio/snaphu not installed in minimal env")

    coreg = tmp_path / "tops"
    geom_dir = coreg / "merged" / "geom_reference"
    geom_dir.mkdir(parents=True)
    for gname in ("lat", "lon", "hgt", "los"):
        for suffix in (".rdr.full", ".rdr.full.xml"):
            (geom_dir / f"{gname}{suffix}").write_text("geom")

    rows, cols = 64, 64
    yy, xx = np.mgrid[0:rows, 0:cols]
    true_phase = (4.0 * np.exp(-(((yy - 32.0) ** 2 + (xx - 32.0) ** 2) / 180.0))).astype(np.float32)
    rng = np.random.default_rng(11)
    slc0 = np.exp(1j * rng.uniform(-np.pi, np.pi, size=(rows, cols))).astype(np.complex64)
    slc1 = (slc0 * np.exp(-1j * true_phase * 0.5)).astype(np.complex64)
    slc2 = (slc0 * np.exp(-1j * true_phase)).astype(np.complex64)

    epochs = _make_epochs([0, 12, 24])
    for ep, arr in zip(epochs, (slc0, slc1, slc2)):
        stamp = ep.acquisition_date.strftime("%Y%m%d")
        ep_dir = coreg / "merged" / "SLC" / stamp
        ep_dir.mkdir(parents=True)
        raw_path = ep_dir / f"{stamp}.slc.full"
        arr.tofile(raw_path)
        (ep_dir / f"{stamp}.slc.full.xml").write_text("<imageFile/>")
        (ep_dir / f"{stamp}.slc.full.vrt").write_text(
            f'<VRTDataset rasterXSize="{cols}" rasterYSize="{rows}">'
            f'<VRTRasterBand dataType="CFloat32" band="1" subClass="VRTRawRasterBand">'
            f'<SourceFilename relativeToVRT="1">{stamp}.slc.full</SourceFilename>'
            f"<ImageOffset>0</ImageOffset><PixelOffset>8</PixelOffset>"
            f"<LineOffset>{cols * 8}</LineOffset>"
            f"</VRTRasterBand></VRTDataset>"
        )

    net = build_pair_network(epochs, NetworkConfig(strategy="dense_sbas", max_temporal_days=12))
    monkeypatch.setenv("DHARA_IFG_WORKERS", "2")
    monkeypatch.setenv("DHARA_SNAPHU_WORKERS", "2")
    manifest = run_interferometry_and_unwrap(
        stack={"coreg_dir": coreg, "epochs": epochs},
        network=net,
        config={"run_id": "PAR2", "pipeline": {"unwrapper": "snaphu", "multilook_looks": (2, 2)}},
        work_dir=tmp_path / "out_par",
    )
    assert manifest.failed_pairs == ()
    assert len(manifest.pair_ids) == 2
