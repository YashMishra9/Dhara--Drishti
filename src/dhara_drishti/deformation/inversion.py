"""SBAS time-series phase inversion and reference anchoring (MOD-06).

Inverts unwrapped interferogram pairs onto epoch displacements (meters / mm LOS)
using OLS or coherence-weighted least squares while anchoring a verified stable
reference pixel and preserving NoData masks strictly.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from dhara_drishti.interferometry.network import EpochMeta
from dhara_drishti.interferometry.unwrap import UnwrappedStackManifest

LOGGER = logging.getLogger("dhara_drishti.deformation.inversion")

SENTINEL1_C_BAND_WAVELENGTH_M = 0.05546576


class InversionError(RuntimeError):
    """Raised when SBAS matrix rank, reference pixel, or array inputs are invalid."""


@dataclass(frozen=True)
class InversionResult:
    """Epoch-resolved LOS displacement cube and inversion fit diagnostics."""

    epochs: tuple[EpochMeta, ...]
    displacement_los_m: np.ndarray  # (n_epochs, H, W), NaN outside valid_mask
    displacement_los_mm: np.ndarray  # (n_epochs, H, W), NaN outside valid_mask
    residual_rms_rad: np.ndarray  # (H, W)
    temporal_coherence: np.ndarray  # (H, W) in [0, 1]
    reference_rc: tuple[int, int]
    valid_mask: np.ndarray
    matrix_rank: int
    wavelength_m: float
    metadata: dict[str, Any] = field(default_factory=dict)


def validate_reference_pixel(
    valid_mask: np.ndarray,
    reference_rc: tuple[int, int] | None,
    coherence_stack: np.ndarray | None = None,
) -> tuple[int, int]:
    """Validate an explicit (row, col) reference pixel or choose highest-coherence valid pixel."""
    mask = np.asarray(valid_mask, dtype=bool)
    if mask.ndim != 2 or int(np.count_nonzero(mask)) == 0:
        raise InversionError("Valid-pixel mask is empty or not 2D; cannot select reference pixel.")

    height, width = mask.shape
    if reference_rc is not None:
        r, c = int(reference_rc[0]), int(reference_rc[1])
        if not (0 <= r < height and 0 <= c < width):
            raise InversionError(
                f"Reference pixel {reference_rc} out of bounds for raster shape {(height, width)}."
            )
        if not mask[r, c]:
            raise InversionError(
                f"Reference pixel {reference_rc} falls on NaN/masked pixel; choose a valid stable pixel."
            )
        return (r, c)

    if coherence_stack is not None:
        mean_coh = np.nanmean(np.asarray(coherence_stack, dtype=np.float64), axis=0)
        scored = np.where(mask & np.isfinite(mean_coh), mean_coh, -np.inf)
        best_flat = int(np.argmax(scored))
        r, c = divmod(best_flat, width)
        return (r, c)

    valid_coords = np.argwhere(mask)
    return (int(valid_coords[0, 0]), int(valid_coords[0, 1]))


def _solve_chunked_wls(
    design_reduced: np.ndarray,
    y_valid: np.ndarray,
    weights_valid: np.ndarray,
    chunk_size: int = 8192,
) -> np.ndarray:
    """Solve per-pixel weighted least squares (B^T W B) x = B^T W y in memory-bounded chunks."""
    n_px = y_valid.shape[1]
    n_unknown = design_reduced.shape[1]
    out = np.empty((n_unknown, n_px), dtype=np.float64)

    for start in range(0, n_px, chunk_size):
        end = min(start + chunk_size, n_px)
        y_blk = y_valid[:, start:end]  # (M, K)
        w_blk = weights_valid[:, start:end]  # (M, K)

        # Normal matrices across K pixels: (K, E-1, E-1) and RHS (K, E-1)
        bw = design_reduced[None, :, :] * w_blk.T[:, :, None]
        normal = np.einsum("kmi,mj->kij", bw, design_reduced)
        rhs = np.einsum("kmi,mk->ki", bw, y_blk)

        # Solve regularised if weights happen to zero out an edge at a pixel; check singular failure cleanly.
        try:
            sol_blk = np.linalg.solve(normal, rhs[..., None])[..., 0]
        except np.linalg.LinAlgError as exc:
            raise InversionError(
                "Weighted SBAS normal matrix became singular on masked/zero-weight pixels."
            ) from exc
        out[:, start:end] = sol_blk.T

    return out


def invert_sbas_network(
    unwrapped: UnwrappedStackManifest,
    reference_rc: tuple[int, int] | None = None,
    wavelength_m: float = SENTINEL1_C_BAND_WAVELENGTH_M,
    coherence_weights: bool = True,
) -> InversionResult:
    """Invert unwrapped interferograms into epoch LOS displacements (`mm` & `m`).

    Phase convention (unified with ISCE2 / MintPy):
      unwrapped phase difference dphi_ij = -(4*pi/lambda) * (d_LOS,j - d_LOS,i),
      so displacement d_LOS = -(wavelength_m / (4*pi)) * phi, where negative
      values represent subsidence away from the satellite sensor.
    """
    if wavelength_m <= 0:
        raise InversionError(f"wavelength_m must be positive; got {wavelength_m}.")
    if unwrapped.unwrapped_phase_rad is None:
        raise InversionError(
            "UnwrappedStackManifest contains no in-memory unwrapped_phase_rad cube to invert."
        )

    network = unwrapped.network
    n_epochs = len(network.epochs)
    n_pairs = len(network.edges)
    if network.matrix_rank < n_epochs - 1:
        raise InversionError(
            f"Rank-deficient SBAS network: rank {network.matrix_rank} < required {n_epochs - 1}."
        )

    dphi = np.asarray(unwrapped.unwrapped_phase_rad, dtype=np.float64)
    if dphi.ndim != 3 or dphi.shape[0] != n_pairs:
        raise InversionError(
            f"Unwrapped stack shape {dphi.shape} does not match PairNetwork pairs ({n_pairs})."
        )
    _, height, width = dphi.shape

    base_valid = (
        np.all(np.isfinite(dphi), axis=0)
        if unwrapped.valid_mask is None
        else (np.asarray(unwrapped.valid_mask, dtype=bool) & np.all(np.isfinite(dphi), axis=0))
    )

    ref_r, ref_c = validate_reference_pixel(
        base_valid,
        reference_rc=reference_rc,
        coherence_stack=unwrapped.coherence,
    )

    # Anchor phase relative to the reference pixel across every interferogram pair.
    dphi_ref = dphi[:, ref_r, ref_c][:, None, None]
    dphi_rel = dphi - dphi_ref

    design = network.build_incidence_matrix()  # (n_pairs, n_epochs)
    # Fix epoch 0 displacement phase phi_0 == 0 by omitting column 0.
    design_reduced = design[:, 1:]

    valid_idx = np.flatnonzero(base_valid.ravel())
    y_valid = dphi_rel.reshape(n_pairs, -1)[:, valid_idx]  # (n_pairs, n_valid)

    use_wls = (
        coherence_weights and unwrapped.coherence is not None and len(network.edges) > n_epochs - 1
    )
    if use_wls:
        coh = np.asarray(unwrapped.coherence, dtype=np.float64).reshape(n_pairs, -1)[:, valid_idx]
        weights = np.clip(coh, 0.05, 1.0) ** 2
        phi_unknown = _solve_chunked_wls(design_reduced, y_valid, weights)
    else:
        pinv = np.linalg.pinv(design_reduced)
        phi_unknown = pinv @ y_valid

    phi_epochs_valid = np.vstack([np.zeros((1, valid_idx.size), dtype=np.float64), phi_unknown])

    # Residuals & temporal coherence per valid pixel
    pred_pairs = design @ phi_epochs_valid
    resid = y_valid - pred_pairs
    rms_valid = np.sqrt(np.mean(resid * resid, axis=0))
    tcoh_valid = np.abs(np.mean(np.exp(1j * resid), axis=0))

    phase_to_m = -wavelength_m / (4.0 * np.pi)
    disp_m = np.full((n_epochs, height, width), np.nan, dtype=np.float32)
    disp_m_flat = disp_m.reshape(n_epochs, -1)
    disp_m_flat[:, valid_idx] = (phi_epochs_valid * phase_to_m).astype(np.float32)
    disp_mm = (disp_m * 1000.0).astype(np.float32)

    residual_rms = np.full((height, width), np.nan, dtype=np.float32)
    residual_rms.ravel()[valid_idx] = rms_valid.astype(np.float32)

    temporal_coherence = np.full((height, width), np.nan, dtype=np.float32)
    temporal_coherence.ravel()[valid_idx] = tcoh_valid.astype(np.float32)

    LOGGER.info(
        "Completed SBAS inversion",
        extra={
            "module_id": "MOD-06",
            "stage": "inversion",
            "n_epochs": n_epochs,
            "n_pairs": n_pairs,
            "n_valid_pixels": int(valid_idx.size),
            "reference_rc": [ref_r, ref_c],
        },
    )

    return InversionResult(
        epochs=network.epochs,
        displacement_los_m=disp_m,
        displacement_los_mm=disp_mm,
        residual_rms_rad=residual_rms,
        temporal_coherence=temporal_coherence,
        reference_rc=(ref_r, ref_c),
        valid_mask=base_valid,
        matrix_rank=network.matrix_rank,
        wavelength_m=wavelength_m,
        metadata={
            "phase_sign_convention": "positive_los_toward_satellite_negative_subsidence",
            "solver": "wls_coherence" if use_wls else "ols_pinv",
        },
    )


def build_mintpy_config_text(
    unwrapped_dir: Path,
    *,
    coreg_dir: Path | None = None,
    geom_reference_dir: Path | None = None,
    reference_latlon: tuple[float, float] | None = None,
    min_temporal_coherence: float = 0.5,
    tropospheric_delay_method: str = "no",
    network_inversion_weight: str = "var",
    utm_epsg: int | None = None,
) -> str:
    """Render reproducible MintPy `smallbaselineApp.cfg` parameters for ISCE2 stacks."""
    ref_lalo = (
        f"{reference_latlon[0]:.6f}, {reference_latlon[1]:.6f}" if reference_latlon else "auto"
    )
    stack_root = Path(coreg_dir) if coreg_dir is not None else Path(unwrapped_dir)
    geom_root = (
        Path(geom_reference_dir)
        if geom_reference_dir is not None
        else stack_root / "merged" / "geom_reference"
    )
    meta_file = stack_root / "reference" / "IW*.xml"
    baseline_dir = stack_root / "baselines"
    unw_glob = Path(unwrapped_dir) / "interferograms" / "*" / "filt_*.unw"
    cor_glob = Path(unwrapped_dir) / "interferograms" / "*" / "filt_*.cor"
    conn_glob = Path(unwrapped_dir) / "interferograms" / "*" / "filt_*.unw.conncomp"

    def _pick_geom(stem: str) -> Path:
        multilooked = geom_root / f"{stem}.rdr"
        return multilooked if multilooked.is_file() else geom_root / f"{stem}.rdr.full"

    lines = [
        "mintpy.load.processor        = isce",
        f"mintpy.load.metaFile         = {meta_file}",
        f"mintpy.load.baselineDir      = {baseline_dir}",
        f"mintpy.load.unwFile          = {unw_glob}",
        f"mintpy.load.corFile          = {cor_glob}",
        f"mintpy.load.connCompFile     = {conn_glob}",
        f"mintpy.load.demFile          = {_pick_geom('hgt')}",
        f"mintpy.load.lookupYFile      = {_pick_geom('lat')}",
        f"mintpy.load.lookupXFile      = {_pick_geom('lon')}",
        f"mintpy.load.incAngleFile     = {_pick_geom('los')}",
        f"mintpy.reference.lalo        = {ref_lalo}",
        f"mintpy.networkInversion.weightFunc = {network_inversion_weight}",
        f"mintpy.networkInversion.minTempCoh = {min_temporal_coherence}",
        f"mintpy.troposphericDelay.method    = {tropospheric_delay_method}",
        "mintpy.deramp                = linear",
        "mintpy.geocode               = yes",
        "mintpy.plot                  = no",
    ]
    if utm_epsg is not None:
        lines.append(f"# target_comparison_crs      = EPSG:{int(utm_epsg)}")
    return "\n".join(lines)
