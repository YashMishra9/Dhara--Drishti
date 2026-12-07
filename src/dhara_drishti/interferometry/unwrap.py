"""Phase filtering, unwrapping wrappers, and MOD-05 orchestration entrypoints.

Implements:
- Explicit tool/binary availability validation for external unwrappers (`snaphu`, `tophu`).
- Pure-CPU deterministic phase-unwrapping helper (`poisson_dct_synthetic`) scoped
  exclusively to continuous synthetic verification rasters without SNAPHU binaries.
- Clean telemetry hookup compatible with MOD-02's `profile_stage()` when available.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Literal

import numpy as np
from scipy.fft import dctn, idctn

from dhara_drishti.interferometry.ifg import (
    InterferogramError,
    InterferogramStack,
    build_isce2_ifg_command,
    generate_interferograms_from_slc_cube,
    goldstein_filter_2d,
    prepare_disk_pair_specs,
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
            extra={"module_id": module_id, "stage": stage_name, "run_id": run_id, "config_hash": config_hash},
        )
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            LOGGER.info(
                "Finished stage in %.4fs",
                elapsed,
                extra={"module_id": module_id, "stage": stage_name, "run_id": run_id, "config_hash": config_hash},
            )
            if ledger is not None and hasattr(ledger, "record_stage") and callable(ledger.record_stage):
                ledger.record_stage(stage_name=stage_name, wall_sec=elapsed, work_dir=work_dir)
    else:
        with profile_stage(stage_name, work_dir, ledger):
            yield


def unwrap_phase_2d_poisson_synthetic(wrapped_phase: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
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
        raise UnwrappingError(f"Array dimensions must be >= 2x2 for 2D unwrapping; got {phi.shape}.")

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


def _check_external_unwrapper(backend: Literal["snaphu", "tophu"]) -> str:
    """Verify external binary or module availability before spawning long SAR jobs."""
    exe = shutil.which(backend)
    if exe is not None:
        return exe
    if backend == "tophu":
        try:
            import tophu  # noqa: F401  # type: ignore

            return "python -m tophu"
        except ImportError:
            pass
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
    """Build explicit CLI arguments for external `snaphu` or permissive `tophu` unwrapper."""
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


def _run_external_unwrapper_cmd(cmd: list[str], work_dir: Path, timeout_sec: int = 3600) -> subprocess.CompletedProcess[str]:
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
        raise UnwrappingError(f"Unsupported unwrapper {backend!r}; expected one of {VALID_UNWRAPPERS}.")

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
    raw_crs = _extract_attr(stack, "crs_epsg", _extract_attr(city_cfg, "utm_epsg", _extract_attr(city_cfg, "crs_epsg", None)))
    crs_epsg = int(raw_crs) if raw_crs is not None else None
    raw_transform = _extract_attr(stack, "transform", _extract_attr(city_cfg, "transform", None))
    base_transform: tuple[float, float, float, float, float, float] | None = None
    if raw_transform is not None and len(raw_transform) >= 6:
        t = tuple(float(v) for v in raw_transform[:6])
        base_transform = (t[0], t[1], t[2], t[3], t[4], t[5])
    out_transform = base_transform
    if base_transform is not None and slc_cube is not None and (multilook_looks[0] > 1 or multilook_looks[1] > 1):
        out_transform = (
            base_transform[0] * multilook_looks[0],
            base_transform[1],
            base_transform[2],
            base_transform[3],
            base_transform[4] * multilook_looks[1],
            base_transform[5],
        )
    ifg_stack: InterferogramStack | None = None

    with stage_profiler("interferogram_coherence", work_path, ledger, module_id="MOD-05", run_id=run_id, config_hash=config_hash):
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
                raise UnwrappingError("CoregStackManifest requires coreg_dir or slc_cube for unwrapping.")
            if backend not in ("snaphu", "tophu"):
                raise UnwrappingError(
                    f"Real on-disk topsStack stacks require 'snaphu' or 'tophu', got {backend!r}."
                )
            coreg_path = Path(coreg_dir)
            pair_specs = prepare_disk_pair_specs(coreg_path, work_path, network)
            for spec in pair_specs:
                spec.pair_dir.mkdir(parents=True, exist_ok=True)
            ifg_cmd = build_isce2_ifg_command(
                coreg_stack_dir=coreg_path,
                work_dir=work_path,
                network=network,
                multilook_looks=multilook_looks,
            )
            _run_external_unwrapper_cmd(ifg_cmd, work_dir=work_path)

    with stage_profiler("filtering_unwrapping", work_path, ledger, module_id="MOD-05", run_id=run_id, config_hash=config_hash):
        if backend in ("snaphu", "tophu") and ifg_stack is None:
            exe = _check_external_unwrapper(backend)  # type: ignore[arg-type]
            coreg_path = Path(_extract_attr(stack, "coreg_dir"))
            pair_specs = prepare_disk_pair_specs(coreg_path, work_path, network)
            failed_pairs: list[str] = []
            pair_records: list[dict[str, Any]] = []
            for spec in pair_specs:
                cmd = _build_unwrapper_command(
                    exe=exe,
                    backend=backend,  # type: ignore[arg-type]
                    pair_spec=spec,
                    multilook_looks=multilook_looks,
                    pre_unwrap_coherence_min=coh_min,
                )
                _run_external_unwrapper_cmd(cmd, work_dir=spec.pair_dir)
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
            pair_mask = ifg_stack.pre_unwrap_mask[idx] if ifg_stack.pre_unwrap_mask.ndim == 3 else ifg_stack.pre_unwrap_mask
            if int(np.count_nonzero(pair_mask)) == 0:
                raise InterferogramError(f"Pair {ifg_stack.pair_ids[idx]} has zero valid pixels to unwrap.")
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
