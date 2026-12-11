"""Phase filtering, unwrapping wrappers, and MOD-05 orchestration entrypoints.

Implements:
- Explicit tool/binary availability validation for external unwrappers (`snaphu`, `tophu`).
- Pure-CPU deterministic phase-unwrapping helper (`poisson_dct_synthetic`) scoped
  exclusively to continuous synthetic verification rasters without SNAPHU binaries.
- Clean telemetry hookup compatible with MOD-02's `profile_stage()` when available.
"""

from __future__ import annotations

import concurrent.futures
import importlib.util
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Literal

import numpy as np
from scipy.fft import dctn, idctn

from dhara_drishti.interferometry.ifg import (
    DiskPairSpec,
    InterferogramError,
    InterferogramStack,
    build_isce2_ifg_command,
    build_tops_stack_pair_commands,
    generate_interferograms_from_slc_cube,
    generate_merged_slc_pair_rasters,
    goldstein_filter_2d,
    prepare_disk_pair_specs,
    resolve_tops_stack_script,
    wrap_phase,
)
from dhara_drishti.interferometry.network import EpochMeta, PairNetwork, save_pair_network_manifest

LOGGER = logging.getLogger("dhara_drishti.interferometry.unwrap")

VALID_UNWRAPPERS = ("snaphu", "tophu", "poisson_dct_synthetic")


class UnwrappingError(RuntimeError):
    """Raised when phase unwrapping prerequisites, execution, or outputs fail."""


@dataclass(frozen=True)
class UnwrappedStackManifest:
    """Output contract passed from MOD-05 to MOD-06 (deformation inversion)."""

    pair_ids: tuple[str, ...]
    epochs: tuple[EpochMeta, ...]
    network: PairNetwork
    unwrapped_phase_rad: np.ndarray | None
    coherence: np.ndarray | None
    connected_components: np.ndarray | None
    valid_mask: np.ndarray | None
    unwrapper_backend: str
    crs_epsg: int | None = None
    transform: tuple[float, float, float, float, float, float] | None = None
    failed_pairs: tuple[str, ...] = field(default_factory=tuple)
    unwrapped_dir: Path | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@contextmanager
def stage_profiler(
    stage_name: str,
    work_dir: Path,
    ledger: Any,
    *,
    module_id: str = "MOD-05",
    run_id: str = "",
    config_hash: str = "",
) -> Iterator[None]:
    """Use MOD-02 profile_stage when present; otherwise log wall-clock telemetry cleanly."""
    try:
        from dhara_drishti.telemetry.profiler import profile_stage  # type: ignore
    except ImportError:
        start = time.perf_counter()
        LOGGER.info(
            "Starting stage",
            extra={
                "module_id": module_id,
                "stage": stage_name,
                "run_id": run_id,
                "config_hash": config_hash,
            },
        )
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            LOGGER.info(
                "Finished stage in %.4fs",
                elapsed,
                extra={
                    "module_id": module_id,
                    "stage": stage_name,
                    "run_id": run_id,
                    "config_hash": config_hash,
                },
            )
            if (
                ledger is not None
                and hasattr(ledger, "record_stage")
                and callable(ledger.record_stage)
            ):
                ledger.record_stage(stage_name=stage_name, wall_sec=elapsed, work_dir=work_dir)
    else:
        with profile_stage(stage_name, work_dir, ledger):
            yield


def unwrap_phase_2d_poisson_synthetic(
    wrapped_phase: np.ndarray, mask: np.ndarray | None = None
) -> np.ndarray:
    """Unwrap smooth 2D wrapped phase via exact DCT weighted-least-squares Poisson solver.

    Intended strictly for continuous synthetic verification fixtures on pure CPU
    (Ghiglia & Romero 1994 unweighted DCT Poisson solver) when SNAPHU/tophu binaries
    are not installed. Not a replacement for SNAPHU/tophu on noisy real SAR scenes.
    """
    phi = np.asarray(wrapped_phase, dtype=np.float64)
    if phi.ndim != 2:
        raise UnwrappingError(f"Expected 2D wrapped phase array; got shape {phi.shape}.")
    rows, cols = phi.shape
    if rows < 2 or cols < 2:
        raise UnwrappingError(
            f"Array dimensions must be >= 2x2 for 2D unwrapping; got {phi.shape}."
        )

    if mask is not None:
        valid = np.asarray(mask, dtype=bool)
        if int(np.count_nonzero(valid)) == 0:
            raise UnwrappingError("Cannot unwrap an empty valid-pixel mask.")
    else:
        valid = np.isfinite(phi)

    clean_phi = np.where(np.isfinite(phi), phi, 0.0)

    # Wrapped discrete partial differences in [-pi, pi)
    dx = np.zeros_like(clean_phi)
    dy = np.zeros_like(clean_phi)
    dx[:, :-1] = wrap_phase(clean_phi[:, 1:] - clean_phi[:, :-1]).astype(np.float64)
    dy[:-1, :] = wrap_phase(clean_phi[1:, :] - clean_phi[:-1, :]).astype(np.float64)

    # Divergence rho = div(grad_wrapped(phi))
    rho = np.zeros_like(clean_phi)
    rho[:, 0] = dx[:, 0]
    rho[:, 1:] += dx[:, 1:] - dx[:, :-1]
    rho[0, :] += dy[0, :]
    rho[1:, :] += dy[1:, :] - dy[:-1, :]

    # Exact eigenvalues of Neumann 2D discrete Laplacian under DCT-II
    ky = np.arange(rows, dtype=np.float64)[:, None]
    kx = np.arange(cols, dtype=np.float64)[None, :]
    denom = 2.0 * np.cos(np.pi * ky / rows) + 2.0 * np.cos(np.pi * kx / cols) - 4.0

    rho_dct = dctn(rho, type=2, norm="ortho")
    phi_dct = np.zeros_like(rho_dct)
    nonzero = np.abs(denom) > 1e-12
    phi_dct[nonzero] = rho_dct[nonzero] / denom[nonzero]
    unwrapped = idctn(phi_dct, type=2, norm="ortho")

    # Anchor constant piston ambiguity to the first valid pixel's wrapped phase modulo 2*pi
    first_idx = tuple(int(c[0]) for c in np.where(valid))
    k_shift = np.round((clean_phi[first_idx] - unwrapped[first_idx]) / (2.0 * np.pi))
    unwrapped = unwrapped + 2.0 * np.pi * k_shift
    unwrapped[~valid] = np.nan
    return unwrapped.astype(np.float32)


def _run_tophu_snaphu_callback(
    igram: np.ndarray,
    coherence: np.ndarray,
    nlooks: float,
    scratchdir: Path,
) -> tuple[np.ndarray, np.ndarray]:
    """UnwrapCallback adapter delegating to `snaphu.unwrap` (snaphu-py) without isce3.unwrap.snaphu."""
    import snaphu  # type: ignore

    unw, conncomp = snaphu.unwrap(
        np.asanyarray(igram, dtype=np.complex64),
        np.asanyarray(coherence, dtype=np.float32),
        nlooks=nlooks,
        cost="smooth",
        init="mcf",
        scratchdir=scratchdir,
    )
    return np.asarray(unw, dtype=np.float32), np.asarray(conncomp, dtype=np.uint32)


def unwrap_raster_with_tophu(
    int_path: Path,
    cor_path: Path,
    unw_path: Path,
    conncomp_path: Path,
    *,
    multilook_looks: tuple[int, int] = (4, 2),
    downsample_factor: tuple[int, int] = (2, 2),
    ntiles: tuple[int, int] = (1, 1),
    callback: Literal["icu", "snaphu"] = "snaphu",
    min_coherence: float = 0.1,
) -> tuple[Path, Path]:
    """Unwrap on-disk complex interferogram + coherence rasters using `tophu` (`0.2+`).

    Note: `callback="icu"` uses ISCE3's permissive ICU algorithm; `callback="snaphu"`
    uses `snaphu.unwrap` (`snaphu-py` wrapper) to avoid conda-forge `isce3.unwrap.snaphu` gaps.
    """
    try:
        import rasterio  # type: ignore
        import tophu  # type: ignore
    except ImportError as exc:
        raise UnwrappingError(
            "On-disk tophu unwrapping requires `tophu` and `rasterio` in the active environment."
        ) from exc

    # Required by modern GDAL when tophu/isce3 passes MEM:::DATAPOINTER buffers.
    os.environ.setdefault("GDAL_MEM_ENABLE_OPEN", "YES")

    int_file, cor_file = Path(int_path), Path(cor_path)
    unw_file, cc_file = Path(unw_path), Path(conncomp_path)
    if not int_file.is_file() or not cor_file.is_file():
        raise UnwrappingError(
            f"Missing input interferogram/coherence rasters: {int_file}, {cor_file}"
        )

    with rasterio.open(int_file) as src:
        height, width = int(src.height), int(src.width)
        crs = src.crs
        transform = src.transform
        driver = src.driver or "GTiff"

    unw_file.parent.mkdir(parents=True, exist_ok=True)
    cc_file.parent.mkdir(parents=True, exist_ok=True)

    igram_reader = tophu.RasterBand(int_file)
    coh_reader = tophu.RasterBand(cor_file)
    unw_writer = tophu.RasterBand(
        unw_file,
        height=height,
        width=width,
        dtype=np.float32,
        driver=driver,
        crs=crs,
        transform=transform,
    )
    cc_writer = tophu.RasterBand(
        cc_file,
        height=height,
        width=width,
        dtype=np.uint32,
        driver=driver,
        crs=crs,
        transform=transform,
    )

    nlooks = float(max(1, multilook_looks[0] * multilook_looks[1]))
    if callback == "icu":
        unwrap_func = tophu.ICUUnwrap(min_coherence=min_coherence)
    elif importlib.util.find_spec("snaphu") is not None:
        unwrap_func = _run_tophu_snaphu_callback
    else:
        unwrap_func = tophu.SnaphuUnwrap()

    tophu.multiscale_unwrap(
        unw_writer,
        cc_writer,
        igram_reader,
        coh_reader,
        nlooks=nlooks,
        unwrap_func=unwrap_func,
        downsample_factor=downsample_factor,
        ntiles=ntiles,
    )
    return unw_file, cc_file


def unwrap_raster_with_snaphu(
    int_path: Path,
    cor_path: Path,
    unw_path: Path,
    conncomp_path: Path,
    *,
    multilook_looks: tuple[int, int] = (4, 2),
    cost: Literal["smooth", "defo", "topo"] = "smooth",
    init: Literal["mcf", "mst"] = "mcf",
    min_coherence: float = 0.0,
    ntiles: tuple[int, int] = (1, 1),
    scratchdir: Path | None = None,
) -> tuple[Path, Path]:
    """Unwrap on-disk complex interferogram + coherence rasters using `snaphu-py` (SNAPHU v2)."""
    try:
        import rasterio  # type: ignore
        import snaphu  # type: ignore
    except ImportError as exc:
        raise UnwrappingError(
            "On-disk SNAPHU Python unwrapping requires `snaphu` (`snaphu-py`) and `rasterio`."
        ) from exc

    int_file, cor_file = Path(int_path), Path(cor_path)
    unw_file, cc_file = Path(unw_path), Path(conncomp_path)
    if not int_file.is_file() or not cor_file.is_file():
        raise UnwrappingError(
            f"Missing input interferogram/coherence rasters: {int_file}, {cor_file}"
        )

    with rasterio.open(int_file) as src_int, rasterio.open(cor_file) as src_cor:
        igram = src_int.read(1).astype(np.complex64, copy=False)
        coh = src_cor.read(1).astype(np.float32, copy=False)
        if igram.shape != coh.shape:
            raise UnwrappingError(
                f"Interferogram shape {igram.shape} does not match coherence shape {coh.shape}."
            )
        height, width = int(src_int.height), int(src_int.width)
        crs = src_int.crs
        transform = src_int.transform
        driver = src_int.driver or "GTiff"

    valid_mask = (
        np.isfinite(igram.real)
        & np.isfinite(igram.imag)
        & (np.abs(igram) > 0)
        & np.isfinite(coh)
        & (coh >= float(min_coherence))
    )
    if int(np.count_nonzero(valid_mask)) == 0:
        raise UnwrappingError("Cannot unwrap with zero finite pixels meeting min_coherence.")

    clean_igram = np.where(valid_mask, igram, 0.0 + 0.0j).astype(np.complex64)
    clean_coh = np.where(valid_mask, np.clip(coh, 1e-4, 1.0), 0.0).astype(np.float32)
    nlooks = float(max(1, multilook_looks[0] * multilook_looks[1]))

    unw_file.parent.mkdir(parents=True, exist_ok=True)
    cc_file.parent.mkdir(parents=True, exist_ok=True)
    unw_arr, cc_arr = snaphu.unwrap(
        clean_igram,
        clean_coh,
        nlooks=nlooks,
        cost=cost,
        init=init,
        mask=valid_mask,
        ntiles=ntiles,
        scratchdir=scratchdir,
    )
    unw_out = np.where(
        valid_mask & np.isfinite(unw_arr), np.asarray(unw_arr, dtype=np.float32), np.nan
    )
    cc_out = np.where(valid_mask, np.asarray(cc_arr, dtype=np.uint32), np.uint32(0))

    meta_common = {
        "driver": driver,
        "height": height,
        "width": width,
        "count": 1,
        "crs": crs,
        "transform": transform,
    }
    with rasterio.open(unw_file, "w", dtype="float32", nodata=np.nan, **meta_common) as dst:
        dst.write(unw_out.astype(np.float32), 1)
    with rasterio.open(cc_file, "w", dtype="uint32", nodata=0, **meta_common) as dst:
        dst.write(cc_out.astype(np.uint32), 1)
    return unw_file, cc_file


def _write_isce_binary_and_xml(raster_path: Path, isce_dtype: str) -> None:
    """Convert an on-disk rasterio GeoTIFF into ISCE2 raw binary + `.xml` sidecar for MintPy."""
    import rasterio  # type: ignore

    if not raster_path.is_file():
        return
    with rasterio.open(raster_path) as src:
        if src.driver == "ISCE":
            return
        arr = src.read(1)
        height, width = int(src.height), int(src.width)

    if isce_dtype == "BYTE":
        out_arr = np.where(arr > 0, np.clip(arr, 1, 255), 0).astype(np.uint8)
    elif isce_dtype == "FLOAT":
        out_arr = np.asarray(arr, dtype="<f4")
    else:
        raise UnwrappingError(f"Unsupported ISCE sidecar dtype {isce_dtype!r}.")

    tmp_bin = raster_path.with_suffix(raster_path.suffix + ".tmp_isce")
    out_arr.tofile(tmp_bin)
    tmp_bin.replace(raster_path)
    xml_path = Path(f"{raster_path}.xml")
    xml_path.write_text(
        "<imageFile>\n"
        f'  <property name="width"><value>{width}</value></property>\n'
        f'  <property name="length"><value>{height}</value></property>\n'
        '  <property name="number_bands"><value>1</value></property>\n'
        f'  <property name="data_type"><value>{isce_dtype}</value></property>\n'
        '  <property name="scheme"><value>BIL</value></property>\n'
        '  <property name="byte_order"><value>l</value></property>\n'
        f'  <property name="file_name"><value>{raster_path.name}</value></property>\n'
        "</imageFile>\n",
        encoding="utf-8",
    )


def _check_external_unwrapper(backend: Literal["snaphu", "tophu"]) -> str:
    """Verify external binary or module availability before spawning long SAR jobs."""
    if backend == "snaphu":
        unwrap_script = resolve_tops_stack_script("unwrap.py")
        if unwrap_script is not None and (
            shutil.which("snaphu") is not None or importlib.util.find_spec("snaphu") is not None
        ):
            return str(unwrap_script)
        if importlib.util.find_spec("snaphu") is not None:
            return "snaphu_python_api"
        exe = shutil.which("snaphu")
        if exe is not None:
            return exe
    else:
        exe = shutil.which(backend)
        if exe is not None:
            return exe
        if importlib.util.find_spec("tophu") is not None:
            return "tophu_python_api"
    raise UnwrappingError(
        f"Requested unwrapper backend {backend!r} is unavailable on this host PATH/environment. "
        "Verify PH-01/PH-02 WSL2/Linux InSAR toolchain setup before running real unwrapping."
    )


def _build_unwrapper_command(
    exe: str,
    backend: Literal["snaphu", "tophu"],
    pair_spec: Any,
    multilook_looks: tuple[int, int],
    pre_unwrap_coherence_min: float,
) -> list[str]:
    """Build explicit CLI arguments for external `snaphu` / topsStack `unwrap.py` or `tophu`."""
    if backend == "snaphu" and exe.endswith("unwrap.py"):
        return [
            sys.executable,
            exe,
            "-i",
            str(pair_spec.int_path),
            "-u",
            str(pair_spec.unw_path),
            "-c",
            str(pair_spec.cor_path),
            "-r",
            str(multilook_looks[0]),
            "-a",
            str(multilook_looks[1]),
            "-m",
            "snaphu",
        ]
    base_cmd = exe.split()
    return [
        *base_cmd,
        "--backend",
        backend,
        "--pair-id",
        pair_spec.pair_id,
        "--int",
        str(pair_spec.int_path),
        "--cor",
        str(pair_spec.cor_path),
        "--unw",
        str(pair_spec.unw_path),
        "--conncomp",
        str(pair_spec.conncomp_path),
        "--range-looks",
        str(multilook_looks[0]),
        "--azimuth-looks",
        str(multilook_looks[1]),
        "--min-coherence",
        f"{pre_unwrap_coherence_min:.4f}",
    ]


def _run_external_unwrapper_cmd(
    cmd: list[str], work_dir: Path, timeout_sec: int = 3600
) -> subprocess.CompletedProcess[str]:
    """Execute external unwrapper subprocess and fail loudly with stderr diagnostics."""
    proc = subprocess.run(
        cmd,
        cwd=str(work_dir),
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if proc.returncode != 0:
        raise UnwrappingError(
            f"External unwrapper failed (rc={proc.returncode}): {' '.join(cmd)}\n"
            f"STDERR: {proc.stderr.strip()}"
        )
    return proc


def _extract_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _generate_merged_pair_task(
    task: tuple[
        str,
        str,
        str,
        str,
        str,
        str,
        str,
        str,
        str,
        str,
        tuple[int, int],
        float,
        tuple[int, int],
    ],
) -> tuple[str, str]:
    """Generate multilooked interferogram/coherence rasters in a worker process."""
    (
        pair_id,
        primary_date,
        secondary_date,
        primary_slc,
        secondary_slc,
        pair_dir,
        int_path,
        cor_path,
        unw_path,
        conncomp_path,
        multilook_looks,
        goldstein_alpha,
        coherence_win,
    ) = task
    spec = DiskPairSpec(
        pair_id=pair_id,
        primary_date=primary_date,
        secondary_date=secondary_date,
        primary_slc=Path(primary_slc),
        secondary_slc=Path(secondary_slc),
        pair_dir=Path(pair_dir),
        int_path=Path(int_path),
        cor_path=Path(cor_path),
        unw_path=Path(unw_path),
        conncomp_path=Path(conncomp_path),
    )
    out_int, out_cor = generate_merged_slc_pair_rasters(
        spec,
        multilook_looks=multilook_looks,
        goldstein_alpha=goldstein_alpha,
        coherence_window=coherence_win,
    )
    return str(out_int), str(out_cor)


def _unwrap_disk_pair_task(
    task: tuple[str, str, str, str, str, str, str, str, tuple[int, int], float, bool, str, bool],
) -> tuple[dict[str, str], bool]:
    (
        pair_id,
        primary_date,
        secondary_date,
        int_p,
        cor_p,
        unw_p,
        conn_p,
        pair_dir_p,
        multilook_looks,
        coh_min,
        used_merged_gdal,
        exe,
        limit_threads,
    ) = task
    if limit_threads:
        os.environ["OMP_NUM_THREADS"] = "1"
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
    int_path = Path(int_p)
    cor_path = Path(cor_p)
    unw_path = Path(unw_p)
    conn_path = Path(conn_p)
    pair_dir = Path(pair_dir_p)
    if used_merged_gdal or exe == "snaphu_python_api":
        unwrap_raster_with_snaphu(
            int_path,
            cor_path,
            unw_path,
            conn_path,
            multilook_looks=multilook_looks,
            min_coherence=coh_min,
        )
    else:
        cmd = [
            exe,
            "--unwrapper",
            "snaphu",
            "--igram",
            str(int_path),
            "--coherence",
            str(cor_path),
            "--output",
            str(unw_path),
            "--conncomp",
            str(conn_path),
            "--looks",
            f"{multilook_looks[0]}x{multilook_looks[1]}",
            "--coh-min",
            f"{coh_min:.4f}",
        ]
        _run_external_unwrapper_cmd(cmd, work_dir=pair_dir)
    if used_merged_gdal:
        _write_isce_binary_and_xml(unw_path, "FLOAT")
        _write_isce_binary_and_xml(cor_path, "FLOAT")
        _write_isce_binary_and_xml(conn_path, "BYTE")
    ok = (
        unw_path.is_file()
        and unw_path.stat().st_size > 0
        and cor_path.is_file()
        and cor_path.stat().st_size > 0
    )
    record = {
        "pair_id": pair_id,
        "primary_date": primary_date,
        "secondary_date": secondary_date,
        "int_path": str(int_path),
        "cor_path": str(cor_path),
        "unw_path": str(unw_path),
        "conncomp_path": str(conn_path),
    }
    return record, ok


def run_interferometry_and_unwrap(
    stack: Any,
    network: PairNetwork,
    config: Any,
    work_dir: Path,
    ledger: Any = None,
) -> UnwrappedStackManifest:
    """Execute MOD-05 interferogram formation, masking, and phase unwrapping.

    Supports both:
    1. In-memory complex SLC cubes / pre-computed wrapped interferogram stacks (CPU tests).
    2. Real staged SAFE/coregistered directories when external `snaphu` or `tophu`
       binaries/packages are configured and installed.
    """
    work_path = Path(work_dir)
    work_path.mkdir(parents=True, exist_ok=True)

    run_id = str(_extract_attr(config, "run_id", ""))
    config_hash = str(_extract_attr(config, "config_hash", ""))
    pipeline_cfg = _extract_attr(config, "pipeline", config)

    backend = str(_extract_attr(pipeline_cfg, "unwrapper", "snaphu"))
    if backend not in VALID_UNWRAPPERS:
        raise UnwrappingError(
            f"Unsupported unwrapper {backend!r}; expected one of {VALID_UNWRAPPERS}."
        )

    multilook_raw = _extract_attr(pipeline_cfg, "multilook_looks", (1, 1))
    multilook_looks = (int(multilook_raw[0]), int(multilook_raw[1]))
    coh_min = float(_extract_attr(pipeline_cfg, "pre_unwrap_coherence_min", 0.0))
    coherence_win = _extract_attr(pipeline_cfg, "coherence_window", (5, 5))
    coherence_win_tuple = (int(coherence_win[0]), int(coherence_win[1]))
    goldstein_alpha = float(_extract_attr(pipeline_cfg, "goldstein_alpha", 0.0))
    goldstein_patch = int(_extract_attr(pipeline_cfg, "goldstein_patch_size", 16))
    save_pair_network_manifest(network, work_path)

    slc_cube = _extract_attr(stack, "slc_cube", None)
    water_mask = _extract_attr(stack, "water_mask", None)
    city_cfg = _extract_attr(config, "city", config)
    raw_crs = _extract_attr(
        stack,
        "crs_epsg",
        _extract_attr(city_cfg, "utm_epsg", _extract_attr(city_cfg, "crs_epsg", None)),
    )
    crs_epsg = int(raw_crs) if raw_crs is not None else None
    raw_transform = _extract_attr(stack, "transform", _extract_attr(city_cfg, "transform", None))
    base_transform: tuple[float, float, float, float, float, float] | None = None
    if raw_transform is not None and len(raw_transform) >= 6:
        t = tuple(float(v) for v in raw_transform[:6])
        base_transform = (t[0], t[1], t[2], t[3], t[4], t[5])
    out_transform = base_transform
    if (
        base_transform is not None
        and slc_cube is not None
        and (multilook_looks[0] > 1 or multilook_looks[1] > 1)
    ):
        out_transform = (
            base_transform[0] * multilook_looks[0],
            base_transform[1],
            base_transform[2],
            base_transform[3],
            base_transform[4] * multilook_looks[1],
            base_transform[5],
        )
    ifg_stack: InterferogramStack | None = None
    used_merged_gdal = False

    with stage_profiler(
        "interferogram_coherence",
        work_path,
        ledger,
        module_id="MOD-05",
        run_id=run_id,
        config_hash=config_hash,
    ):
        if slc_cube is not None:
            ifg_stack = generate_interferograms_from_slc_cube(
                slc_cube=slc_cube,
                network=network,
                multilook_looks=multilook_looks,
                coherence_window=coherence_win_tuple,
                pre_unwrap_coherence_min=coh_min,
                water_mask=water_mask,
            )
        elif isinstance(stack, InterferogramStack):
            ifg_stack = stack
        else:
            coreg_dir = _extract_attr(stack, "coreg_dir", None)
            if coreg_dir is None:
                raise UnwrappingError(
                    "CoregStackManifest requires coreg_dir or slc_cube for unwrapping."
                )
            if backend not in ("snaphu", "tophu"):
                raise UnwrappingError(
                    f"Real on-disk topsStack stacks require 'snaphu' or 'tophu', got {backend!r}."
                )
            coreg_path = Path(coreg_dir)
            pair_specs = prepare_disk_pair_specs(coreg_path, work_path, network)
            for spec in pair_specs:
                spec.pair_dir.mkdir(parents=True, exist_ok=True)
            if shutil.which("run_files_isce2") is None and all(
                (
                    Path(f"{spec.primary_slc}.vrt").is_file()
                    or Path(f"{spec.primary_slc}.hdr").is_file()
                )
                and not any(spec.primary_slc.parent.glob("IW*"))
                for spec in pair_specs
            ):
                used_merged_gdal = True
                raw_ifg_workers = os.environ.get("DHARA_IFG_WORKERS", "1").strip()
                ifg_workers = max(1, int(raw_ifg_workers)) if raw_ifg_workers else 1
                if ifg_workers > 1 and len(pair_specs) > 1:
                    ifg_tasks = [
                        (
                            spec.pair_id,
                            spec.primary_date,
                            spec.secondary_date,
                            str(spec.primary_slc),
                            str(spec.secondary_slc),
                            str(spec.pair_dir),
                            str(spec.int_path),
                            str(spec.cor_path),
                            str(spec.unw_path),
                            str(spec.conncomp_path),
                            multilook_looks,
                            goldstein_alpha,
                            coherence_win_tuple,
                        )
                        for spec in pair_specs
                    ]
                    with concurrent.futures.ProcessPoolExecutor(max_workers=ifg_workers) as pool:
                        list(pool.map(_generate_merged_pair_task, ifg_tasks))
                else:
                    for spec in pair_specs:
                        generate_merged_slc_pair_rasters(
                            spec,
                            multilook_looks=multilook_looks,
                            goldstein_alpha=goldstein_alpha,
                            coherence_window=coherence_win_tuple,
                        )
            elif (
                resolve_tops_stack_script("generateIgram.py") is not None
                and shutil.which("run_files_isce2") is None
            ):
                for spec in pair_specs:
                    gen_cmd, filt_cmd = build_tops_stack_pair_commands(
                        spec,
                        multilook_looks=multilook_looks,
                        goldstein_alpha=goldstein_alpha if goldstein_alpha > 0 else 0.5,
                    )
                    _run_external_unwrapper_cmd(gen_cmd, work_dir=spec.pair_dir)
                    _run_external_unwrapper_cmd(filt_cmd, work_dir=spec.pair_dir)
            else:
                ifg_cmd = build_isce2_ifg_command(
                    coreg_stack_dir=coreg_path,
                    work_dir=work_path,
                    network=network,
                    multilook_looks=multilook_looks,
                )
                _run_external_unwrapper_cmd(ifg_cmd, work_dir=work_path)

    with stage_profiler(
        "filtering_unwrapping",
        work_path,
        ledger,
        module_id="MOD-05",
        run_id=run_id,
        config_hash=config_hash,
    ):
        if backend in ("snaphu", "tophu") and ifg_stack is None:
            exe = _check_external_unwrapper(backend)  # type: ignore[arg-type]
            coreg_path = Path(_extract_attr(stack, "coreg_dir"))
            pair_specs = prepare_disk_pair_specs(coreg_path, work_path, network)
            failed_pairs: list[str] = []
            pair_records: list[dict[str, Any]] = []
            raw_workers = os.environ.get("DHARA_SNAPHU_WORKERS", "1").strip()
            snaphu_workers = max(1, int(raw_workers)) if raw_workers else 1
            if backend == "snaphu" and used_merged_gdal and snaphu_workers > 1:
                tasks = [
                    (
                        spec.pair_id,
                        spec.primary_date,
                        spec.secondary_date,
                        str(spec.int_path),
                        str(spec.cor_path),
                        str(spec.unw_path),
                        str(spec.conncomp_path),
                        str(spec.pair_dir),
                        multilook_looks,
                        coh_min,
                        used_merged_gdal,
                        exe,
                        True,
                    )
                    for spec in pair_specs
                ]
                with concurrent.futures.ProcessPoolExecutor(max_workers=snaphu_workers) as pool:
                    for record, ok in pool.map(_unwrap_disk_pair_task, tasks):
                        pair_records.append(record)
                        if not ok:
                            failed_pairs.append(record["pair_id"])
            else:
                for spec in pair_specs:
                    if backend == "tophu" and (used_merged_gdal or exe == "tophu_python_api"):
                        cb = str(
                            _extract_attr(
                                pipeline_cfg,
                                "tophu_callback",
                                "icu" if importlib.util.find_spec("snaphu") is None else "snaphu",
                            )
                        )
                        unwrap_raster_with_tophu(
                            spec.int_path,
                            spec.cor_path,
                            spec.unw_path,
                            spec.conncomp_path,
                            multilook_looks=multilook_looks,
                            callback=cb,  # type: ignore[arg-type]
                            min_coherence=max(0.05, coh_min),
                        )
                    elif backend == "snaphu" and (used_merged_gdal or exe == "snaphu_python_api"):
                        unwrap_raster_with_snaphu(
                            spec.int_path,
                            spec.cor_path,
                            spec.unw_path,
                            spec.conncomp_path,
                            multilook_looks=multilook_looks,
                            min_coherence=coh_min,
                        )
                    else:
                        cmd = _build_unwrapper_command(
                            exe=exe,
                            backend=backend,  # type: ignore[arg-type]
                            pair_spec=spec,
                            multilook_looks=multilook_looks,
                            pre_unwrap_coherence_min=coh_min,
                        )
                        _run_external_unwrapper_cmd(cmd, work_dir=spec.pair_dir)
                    if used_merged_gdal:
                        _write_isce_binary_and_xml(spec.unw_path, "FLOAT")
                        _write_isce_binary_and_xml(spec.cor_path, "FLOAT")
                        _write_isce_binary_and_xml(spec.conncomp_path, "BYTE")
                    if (
                        not spec.unw_path.is_file()
                        or spec.unw_path.stat().st_size == 0
                        or not spec.cor_path.is_file()
                        or spec.cor_path.stat().st_size == 0
                    ):
                        failed_pairs.append(spec.pair_id)
                    pair_records.append(
                        {
                            "pair_id": spec.pair_id,
                            "primary_date": spec.primary_date,
                            "secondary_date": spec.secondary_date,
                            "int_path": str(spec.int_path),
                            "cor_path": str(spec.cor_path),
                            "unw_path": str(spec.unw_path),
                            "conncomp_path": str(spec.conncomp_path),
                        }
                    )
            if len(failed_pairs) == len(pair_specs):
                raise UnwrappingError(
                    f"Unwrapping failed for all {len(pair_specs)} pairs (backend={backend})."
                )

            manifest_path = work_path / "unwrapped_stack_manifest.json"
            geom_ref_dir = coreg_path / "merged" / "geom_reference"
            manifest_path.write_text(
                json.dumps(
                    {
                        "geometry": "radar",
                        "coreg_dir": str(coreg_path),
                        "geom_reference_dir": str(geom_ref_dir),
                        "unwrapper_backend": backend,
                        "multilook_looks": list(multilook_looks),
                        "pre_unwrap_coherence_min": coh_min,
                        "goldstein_alpha": goldstein_alpha,
                        "pairs": pair_records,
                        "failed_pairs": failed_pairs,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            return UnwrappedStackManifest(
                pair_ids=tuple(edge.pair_id for edge in network.edges),
                epochs=network.epochs,
                network=network,
                unwrapped_phase_rad=None,
                coherence=None,
                connected_components=None,
                valid_mask=None,
                unwrapper_backend=backend,
                crs_epsg=crs_epsg,
                transform=out_transform,
                failed_pairs=tuple(failed_pairs),
                unwrapped_dir=work_path,
                metadata={
                    "mode": "external_subprocess",
                    "geometry": "radar",
                    "coreg_dir": str(coreg_path),
                    "geom_reference_dir": str(geom_ref_dir),
                    "unwrapped_manifest_json": str(manifest_path),
                    "multilook_looks": multilook_looks,
                    "snaphu_workers": snaphu_workers
                    if (backend == "snaphu" and used_merged_gdal)
                    else 1,
                },
            )

        if ifg_stack is None:
            raise UnwrappingError("No SLC cube or InterferogramStack found in stack input.")

        if backend != "poisson_dct_synthetic":
            # Verify external binary cleanly even before running when user requested snaphu/tophu.
            _check_external_unwrapper(backend)  # type: ignore[arg-type]
            raise UnwrappingError(
                f"In-memory array stack cannot invoke disk-based binary {backend!r} without staged files; "
                "pass staged coreg_dir or backend='poisson_dct_synthetic' for synthetic CPU testing."
            )

        n_pairs, height, width = ifg_stack.wrapped_phase_rad.shape
        unwrapped_cube = np.full((n_pairs, height, width), np.nan, dtype=np.float32)
        conn_comp = np.zeros((n_pairs, height, width), dtype=np.int32)

        for idx in range(n_pairs):
            pair_mask = (
                ifg_stack.pre_unwrap_mask[idx]
                if ifg_stack.pre_unwrap_mask.ndim == 3
                else ifg_stack.pre_unwrap_mask
            )
            if int(np.count_nonzero(pair_mask)) == 0:
                raise InterferogramError(
                    f"Pair {ifg_stack.pair_ids[idx]} has zero valid pixels to unwrap."
                )
            wrapped_pair = (
                goldstein_filter_2d(
                    ifg_stack.wrapped_phase_rad[idx],
                    alpha=goldstein_alpha,
                    patch_size=goldstein_patch,
                )
                if goldstein_alpha > 0.0
                else ifg_stack.wrapped_phase_rad[idx]
            )
            unwrapped_cube[idx] = unwrap_phase_2d_poisson_synthetic(wrapped_pair, mask=pair_mask)
            conn_comp[idx, pair_mask] = 1

        common_valid = np.all(np.isfinite(unwrapped_cube), axis=0)
        if int(np.count_nonzero(common_valid)) == 0:
            raise UnwrappingError("Zero pixels survived across all unwrapped interferograms.")

        return UnwrappedStackManifest(
            pair_ids=ifg_stack.pair_ids,
            epochs=network.epochs,
            network=network,
            unwrapped_phase_rad=unwrapped_cube,
            coherence=ifg_stack.coherence,
            connected_components=conn_comp,
            valid_mask=common_valid,
            unwrapper_backend=backend,
            crs_epsg=crs_epsg,
            transform=out_transform,
            unwrapped_dir=work_path,
            metadata={
                "mode": "synthetic_cpu",
                "multilook_looks": multilook_looks,
                "pre_unwrap_coherence_min": coh_min,
            },
        )
